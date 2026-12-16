import sys
import time
from collections.abc import Callable
from functools import wraps

import structlog
from structlog.stdlib import BoundLogger

from fedcueguard.types import (
    DurationSeconds,
    FailureDetail,
    FailureType,
    LogEvent,
    LogField,
    LogFields,
    LogLevel,
    LogTimestampFormat,
    LogVerbosity,
    OperationName,
)


def configure_logging(verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    threshold = LogLevel.DEBUG if verbosity is LogVerbosity.DEBUG else LogLevel.INFO
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(threshold),
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt=LogTimestampFormat.ISO),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(sys.stderr),
    )


def _emit(level: LogLevel, event: LogEvent, fields: LogFields) -> None:
    logger: BoundLogger = structlog.stdlib.get_logger()
    logger.log(level, event, **fields)


def _observed[**Parameters, Result](
    operation: Callable[Parameters, Result], finish_level: LogLevel
) -> Callable[Parameters, Result]:
    name = OperationName(f"{operation.__module__}.{operation.__qualname__}")

    @wraps(operation)
    def run(*args: Parameters.args, **kwargs: Parameters.kwargs) -> Result:
        _emit(LogLevel.DEBUG, LogEvent.OPERATION_STARTED, {LogField.OPERATION: name})
        started = time.perf_counter()
        succeeded = False
        try:
            result = operation(*args, **kwargs)
            succeeded = True
        finally:
            fields = {
                LogField.OPERATION: name,
                LogField.SECONDS: DurationSeconds(time.perf_counter() - started),
            }
            if succeeded:
                _emit(finish_level, LogEvent.OPERATION_FINISHED, fields)
            else:
                failure = sys.exception()
                _emit(
                    LogLevel.ERROR,
                    LogEvent.OPERATION_FAILED,
                    {
                        **fields,
                        LogField.FAILURE_TYPE: FailureType(type(failure).__name__),
                        LogField.DETAIL: FailureDetail(f"{failure}"),
                    },
                )
        return result

    return run


def stage[**Parameters, Result](
    operation: Callable[Parameters, Result],
) -> Callable[Parameters, Result]:
    return _observed(operation, LogLevel.INFO)


def step[**Parameters, Result](
    operation: Callable[Parameters, Result],
) -> Callable[Parameters, Result]:
    return _observed(operation, LogLevel.DEBUG)
