import React from "react";

interface ErrorAlertProps {
  errors?: Array<unknown>;
  message?: string | null;
}

export function extractErrorMessage(err: unknown): string | null {
  if (!err) return null;
  if (err instanceof Error) return err.message;
  if (typeof err === "string") return err;
  return "Request failed. Please check your input and try again.";
}

export const ErrorAlert: React.FC<ErrorAlertProps> = ({ errors = [], message = null }) => {
  const activeMessage =
    message ||
    errors.map(extractErrorMessage).find((msg): msg is string => Boolean(msg)) ||
    null;

  if (!activeMessage) return null;

  return (
    <div
      role="alert"
      className="p-3 rounded-xl bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm"
    >
      {activeMessage}
    </div>
  );
};
