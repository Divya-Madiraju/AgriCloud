"""Phase 6A Tests: Partitioned Stream Engine, DAG Orchestration, Airflow DAGs & Distributed Map-Reduce."""

from __future__ import annotations

from pathlib import Path

import pytest

from data_engineering.airflow.dags.agricloud_dags import build_agricloud_dags
from data_engineering.orchestration.dag_executor import DagValidationError, WorkflowDag
from data_engineering.processing.distributed_runner import distributed_sensor_aggregation
from data_engineering.streaming.kafka_engine import PartitionedStreamBroker, compute_windowed_iot_aggregates


def test_partitioned_stream_offsets_lag_and_dlq(tmp_path: Path) -> None:
    broker = PartitionedStreamBroker(storage_dir=tmp_path / "streams", default_partitions=3)
    for i in range(6):
        broker.produce("iot.sensors", key=f"device-{i % 3}", value={"metric_name": "soil_moisture", "metric_value": 25.0 + i, "is_anomaly": i == 5})

    lag_before = broker.get_topic_metrics("iot.sensors", consumer_group="grp-a")
    assert lag_before["total_messages"] == 6
    assert lag_before["total_lag"] == 6

    def _proc(rec):
        if rec.value.get("is_anomaly"):
            raise ValueError("Injected stream failure")

    consumed = broker.consume_group("iot.sensors", consumer_group="grp-a", processor=_proc)
    assert consumed["consumed_count"] == 6
    assert consumed["dlq_routed"] == 1

    lag_after = broker.get_topic_metrics("iot.sensors", consumer_group="grp-a")
    assert lag_after["total_lag"] == 0
    assert lag_after["dlq_messages"] == 1

    agg = compute_windowed_iot_aggregates(consumed["records"])
    assert agg["metrics"]["soil_moisture"]["count"] == 6
    assert agg["metrics"]["soil_moisture"]["anomaly_count"] == 1


def test_workflow_dag_execution_retries_and_cycle_rejection() -> None:
    dag = WorkflowDag("test_etl", schedule="@hourly")
    attempts = {"n": 0}

    def _flaky(_ctx):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("transient error")
        return {"rows": 42}

    dag.add_task("extract", _flaky, retries=1)
    dag.add_task("transform", lambda ctx: {"doubled": ctx["extract"]["rows"] * 2}, upstream_ids=["extract"])

    res = dag.execute()
    assert res["status"] == "succeeded"
    assert res["tasks"]["extract"]["attempts"] == 2
    assert res["tasks"]["transform"]["output"]["doubled"] == 84

    # Failure propagation blocks downstream
    fail_dag = WorkflowDag("fail_etl")
    fail_dag.add_task("step1", lambda _c: (_ for _ in ()).throw(RuntimeError("boom")), retries=0)
    fail_dag.add_task("step2", lambda _c: {"ok": True}, upstream_ids=["step1"])
    fail_res = fail_dag.execute()
    assert fail_res["status"] == "failed"
    assert fail_res["tasks"]["step2"]["status"] == "upstream_failed"

    # Cycle detection
    cyc = WorkflowDag("cyc")
    cyc.add_task("a", lambda _c: {}, upstream_ids=["b"])
    cyc.add_task("b", lambda _c: {}, upstream_ids=["a"])
    with pytest.raises(DagValidationError):
        cyc.topological_order()


def test_agricloud_dags_and_distributed_processing() -> None:
    dags = build_agricloud_dags()
    assert "agricloud_satellite_etl" in dags
    out = dags["agricloud_satellite_etl"].execute()
    assert out["status"] == "succeeded"
    assert out["tasks"]["publish_satellite_summary"]["output"]["scene_count"] == 1

    records = [
        {"metric_name": "soil_moisture", "metric_value": 20.0 + (i % 10), "is_anomaly": i % 25 == 0}
        for i in range(100)
    ]
    dist = distributed_sensor_aggregation(records, num_workers=4)
    assert dist["partitions_processed"] == 4
    assert dist["record_count"] == 100
    assert dist["result"]["metrics"]["soil_moisture"]["count"] == 100
    assert dist["result"]["anomalies"] == 4
