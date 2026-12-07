"""Apache Airflow 2.x DAG Definitions + Unified Local DAG Registry."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict

from data_engineering.orchestration.dag_executor import WorkflowDag
from data_engineering.streaming.kafka_engine import GLOBAL_STREAM_BROKER, compute_windowed_iot_aggregates
from ml.mlops.drift import detect_feature_drift
from ml.pipelines.satellite_iot import compute_vegetation_indices


def task_ingest_satellite_batch(ctx: Dict[str, Any]) -> Dict[str, Any]:
    scenes = ctx.get(
        "scenes",
        [{"red_band": 0.08, "nir_band": 0.51, "blue_band": 0.05, "swir_band": 0.21}],
    )
    processed = [
        compute_vegetation_indices(
            red=float(s["red_band"]),
            nir=float(s["nir_band"]),
            blue=float(s.get("blue_band", 0.05)),
            swir=float(s.get("swir_band", 0.22)),
        )
        for s in scenes
    ]
    return {"processed_scenes": len(processed), "indices": processed}


def task_aggregate_iot_stream(ctx: Dict[str, Any]) -> Dict[str, Any]:
    topic = str(ctx.get("iot_topic", "iot.telemetry"))
    consumed = GLOBAL_STREAM_BROKER.consume_group(topic=topic, consumer_group="airflow-warehouse-etl", commit=True)
    agg = compute_windowed_iot_aggregates(consumed["records"])
    return {"consumed": consumed["consumed_count"], "aggregates": agg}


def task_evaluate_ml_drift(ctx: Dict[str, Any]) -> Dict[str, Any]:
    ref = [float(x) for x in ctx.get("reference", [10, 12, 14, 15, 13, 11])]
    cur = [float(x) for x in ctx.get("current", [10, 12, 14, 15, 13, 11])]
    return detect_feature_drift(ref, cur)


def build_agricloud_dags() -> Dict[str, WorkflowDag]:
    """Construct executable topological DAG definitions for all core AgriCloud workflows."""
    sat_dag = WorkflowDag("agricloud_satellite_etl", schedule="0 3 * * *")
    sat_dag.add_task("ingest_satellite_scenes", task_ingest_satellite_batch, retries=2)
    sat_dag.add_task(
        "publish_satellite_summary",
        lambda ctx: {"scene_count": ctx["ingest_satellite_scenes"]["processed_scenes"]},
        upstream_ids=["ingest_satellite_scenes"],
    )

    iot_dag = WorkflowDag("agricloud_iot_stream_warehouse", schedule="0 * * * *")
    iot_dag.add_task("consume_kafka_iot_stream", task_aggregate_iot_stream, retries=2)
    iot_dag.add_task(
        "evaluate_stream_drift",
        task_evaluate_ml_drift,
        upstream_ids=["consume_kafka_iot_stream"],
    )

    return {
        sat_dag.dag_id: sat_dag,
        iot_dag.dag_id: iot_dag,
    }


# Native Apache Airflow 2.x DAG bindings when running inside Airflow worker/scheduler
try:
    from airflow import DAG  # type: ignore
    from airflow.operators.python import PythonOperator  # type: ignore

    default_args = {
        "owner": "agricloud-data-eng",
        "depends_on_past": False,
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    }

    with DAG(
        "agricloud_satellite_etl",
        default_args=default_args,
        start_date=datetime(2026, 1, 1),
        schedule="0 3 * * *",
        catchup=False,
    ) as airflow_satellite_dag:
        t1 = PythonOperator(task_id="ingest_satellite_scenes", python_callable=lambda: task_ingest_satellite_batch({}))
        t2 = PythonOperator(task_id="evaluate_ml_drift", python_callable=lambda: task_evaluate_ml_drift({}))
        t1 >> t2
except ImportError:
    airflow_satellite_dag = None
