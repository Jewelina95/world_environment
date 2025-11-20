"""
Trace Logging System for World Environment
Provides comprehensive logging capabilities for debugging without console output.
All logs are stored in the trace/ directory with timestamps.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from functools import wraps
import traceback


class TraceLogger:
    """
    Centralized logging system that writes all logs to trace files.
    Never uses console logs - everything is persisted to files.
    """

    _instance = None
    _log_dir = Path(__file__).parent / "trace"
    _current_session_file = None
    _session_start_time = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TraceLogger, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """Initialize the logging system."""
        # Create trace directory if it doesn't exist
        self._log_dir.mkdir(exist_ok=True)

        # Create session-specific log file with timestamp
        self._session_start_time = datetime.now()
        timestamp = self._session_start_time.strftime("%Y%m%d_%H%M%S")
        self._current_session_file = self._log_dir / f"session_{timestamp}.log"

        # Write session header
        self._write_log("SESSION_START", {
            "timestamp": self._session_start_time.isoformat(),
            "session_file": str(self._current_session_file)
        })

    def _write_log(self, level: str, data: Any, context: Optional[Dict] = None):
        """
        Write a log entry to the current session file.

        Args:
            level: Log level (DEBUG, INFO, WARNING, ERROR, etc.)
            data: Data to log (can be string, dict, or any JSON-serializable object)
            context: Optional context information (function name, line number, etc.)
        """
        timestamp = datetime.now().isoformat()

        log_entry = {
            "timestamp": timestamp,
            "level": level,
            "data": data if isinstance(data, (dict, list)) else str(data)
        }

        if context:
            log_entry["context"] = context

        # Write to file
        with open(self._current_session_file, 'a') as f:
            f.write(json.dumps(log_entry) + '\n')

    def debug(self, message: str, data: Optional[Dict] = None, context: Optional[Dict] = None):
        """Log debug information."""
        log_data = {"message": message}
        if data:
            log_data["data"] = data
        self._write_log("DEBUG", log_data, context)

    def info(self, message: str, data: Optional[Dict] = None, context: Optional[Dict] = None):
        """Log informational message."""
        log_data = {"message": message}
        if data:
            log_data["data"] = data
        self._write_log("INFO", log_data, context)

    def warning(self, message: str, data: Optional[Dict] = None, context: Optional[Dict] = None):
        """Log warning message."""
        log_data = {"message": message}
        if data:
            log_data["data"] = data
        self._write_log("WARNING", log_data, context)

    def error(self, message: str, error: Optional[Exception] = None, data: Optional[Dict] = None, context: Optional[Dict] = None):
        """Log error message with optional exception details."""
        log_data = {"message": message}
        if error:
            log_data["error"] = {
                "type": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc()
            }
        if data:
            log_data["data"] = data
        self._write_log("ERROR", log_data, context)

    def function_entry(self, func_name: str, args: Optional[Dict] = None, kwargs: Optional[Dict] = None):
        """Log function entry with arguments."""
        log_data = {
            "event": "function_entry",
            "function": func_name
        }
        if args:
            log_data["args"] = args
        if kwargs:
            log_data["kwargs"] = kwargs
        self._write_log("TRACE", log_data, {"function": func_name})

    def function_exit(self, func_name: str, return_value: Any = None, execution_time: Optional[float] = None):
        """Log function exit with return value."""
        log_data = {
            "event": "function_exit",
            "function": func_name
        }
        if return_value is not None:
            # Convert to serializable format
            if hasattr(return_value, '__dict__'):
                log_data["return_value"] = str(type(return_value).__name__)
            else:
                log_data["return_value"] = str(return_value)
        if execution_time:
            log_data["execution_time_ms"] = round(execution_time * 1000, 2)
        self._write_log("TRACE", log_data, {"function": func_name})

    def state_change(self, component: str, old_state: Any, new_state: Any, reason: Optional[str] = None):
        """Log state changes for debugging."""
        log_data = {
            "event": "state_change",
            "component": component,
            "old_state": self._serialize_state(old_state),
            "new_state": self._serialize_state(new_state)
        }
        if reason:
            log_data["reason"] = reason
        self._write_log("STATE", log_data, {"component": component})

    def validation_error(self, validator: str, item: Any, reason: str):
        """Log validation failures."""
        log_data = {
            "event": "validation_error",
            "validator": validator,
            "item": str(item),
            "reason": reason
        }
        self._write_log("VALIDATION", log_data, {"validator": validator})

    def action_applied(self, executor_id: str, action: Dict, result: str):
        """Log applied actions in the simulator."""
        log_data = {
            "event": "action_applied",
            "executor_id": executor_id,
            "action": action,
            "result": result
        }
        self._write_log("ACTION", log_data, {"executor": executor_id})

    def _serialize_state(self, state: Any) -> Any:
        """Serialize state objects for logging."""
        if state is None:
            return None
        if isinstance(state, (str, int, float, bool)):
            return state
        if isinstance(state, (list, tuple)):
            return [self._serialize_state(item) for item in state]
        if isinstance(state, dict):
            return {k: self._serialize_state(v) for k, v in state.items()}
        if hasattr(state, '__dict__'):
            return {
                "_type": type(state).__name__,
                "_data": self._serialize_state(state.__dict__)
            }
        return str(state)

    def get_session_file(self) -> Path:
        """Get the current session log file path."""
        return self._current_session_file

    def create_summary(self, summary_data: Dict):
        """Create a summary log entry for a completed operation."""
        self._write_log("SUMMARY", summary_data)


def trace_function(func):
    """
    Decorator to automatically trace function entry/exit and execution time.
    Usage:
        @trace_function
        def my_function(arg1, arg2):
            ...
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = TraceLogger()
        func_name = f"{func.__module__}.{func.__qualname__}"

        # Log entry with safe serialization
        safe_kwargs = {}
        if kwargs:
            for k, v in kwargs.items():
                try:
                    # Test if value is JSON serializable
                    json.dumps(v)
                    safe_kwargs[k] = v
                except (TypeError, ValueError):
                    # If not serializable, just store the type
                    safe_kwargs[k] = f"<{type(v).__name__}>"

        logger.function_entry(func_name,
                            args={"args_count": len(args)} if args else None,
                            kwargs=safe_kwargs if safe_kwargs else None)

        start_time = datetime.now()
        try:
            result = func(*args, **kwargs)
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.function_exit(func_name, return_value=result, execution_time=execution_time)
            return result
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"Exception in {func_name}", error=e,
                        data={"execution_time_ms": round(execution_time * 1000, 2)})
            raise

    return wrapper


# Global logger instance
logger = TraceLogger()
