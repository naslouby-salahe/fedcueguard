import itertools
import logging
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime
from functools import wraps

import structlog
from structlog.stdlib import BoundLogger

from fedcueguard.config import runtime_settings
from fedcueguard.paths import run_log_path
from fedcueguard.types import (
    CallCount,
    DurationSeconds,
    FailureDetail,
    FailureType,
    ItemCount,
    LogEvent,
    LogField,
    LogFields,
    LoggerName,
    LogLevel,
    LogTimestampFormat,
    LogVerbosity,
    OperationName,
    TextEncoding,
    Unit,
)


def configure_logging(verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    target = run_log_path(datetime.now(UTC))
    target.parent.mkdir(parents=True, exist_ok=True)
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(LogLevel.DEBUG if verbosity is LogVerbosity.DEBUG else LogLevel.INFO)
    close_logging()
    logger = logging.getLogger(LoggerName.APPLICATION)
    logger.addHandler(console)
    logger.addHandler(logging.FileHandler(target, encoding=TextEncoding.UTF8))
    logger.setLevel(LogLevel.DEBUG)
    logger.propagate = False
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt=LogTimestampFormat.ISO),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )


def close_logging() -> None:
    logger = logging.getLogger(LoggerName.APPLICATION)
    for handler in tuple(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def emit(level: LogLevel, event: LogEvent, fields: LogFields) -> None:
    logger: BoundLogger = structlog.stdlib.get_logger(LoggerName.APPLICATION)
    logger.log(level, event, **fields)


def _emit_failure(fields: LogFields) -> None:
    failure = sys.exception()
    logger: BoundLogger = structlog.stdlib.get_logger(LoggerName.APPLICATION)
    logger.log(
        LogLevel.ERROR,
        LogEvent.OPERATION_FAILED,
        exc_info=True,
        **fields,
        **{
            LogField.FAILURE_TYPE: FailureType(type(failure).__name__),
            LogField.DETAIL: FailureDetail(f"{failure}"),
        },
    )


def _is_sampled(call: CallCount) -> bool:
    spacing = Unit.DECADE
    while spacing * Unit.DECADE <= call:
        spacing *= Unit.DECADE
    return call <= runtime_settings().calls_logged_in_full or call % spacing == 0


def _observed[**Parameters, Result](
    operation: Callable[Parameters, Result], finish_level: LogLevel
) -> Callable[Parameters, Result]:
    name = OperationName(f"{operation.__module__}.{operation.__qualname__}")
    counter = itertools.count(1)

    @wraps(operation)
    def run(*args: Parameters.args, **kwargs: Parameters.kwargs) -> Result:
        call = CallCount(next(counter))
        if _is_sampled(call):
            emit(LogLevel.DEBUG, LogEvent.OPERATION_STARTED, {LogField.OPERATION: name})
        started = time.perf_counter()
        succeeded = False
        try:
            result = operation(*args, **kwargs)
            succeeded = True
        finally:
            fields: LogFields = {
                LogField.OPERATION: name,
                LogField.CALLS: call,
                LogField.SECONDS: DurationSeconds(time.perf_counter() - started),
            }
            if not succeeded:
                _emit_failure(fields)
            elif _is_sampled(call):
                emit(finish_level, LogEvent.OPERATION_FINISHED, fields)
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


def tracked[Item](items: Iterable[Item], total: ItemCount, label: OperationName) -> Iterator[Item]:
    started = reported = time.perf_counter()
    for done, item in enumerate(items, start=1):
        yield item
        now = time.perf_counter()
        if done == total or now - reported >= runtime_settings().report_every_seconds:
            reported = now
            emit(
                LogLevel.INFO,
                LogEvent.PROGRESS,
                {
                    LogField.OPERATION: label,
                    LogField.DONE: ItemCount(done),
                    LogField.TOTAL: total,
                    LogField.SECONDS: DurationSeconds(now - started),
                },
            )
