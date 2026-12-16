from fedcueguard.runtime.logs import emit, stage
from fedcueguard.types import (
    AcceleratorError,
    DeviceName,
    LogEvent,
    LogField,
    LogLevel,
    TorchDevice,
    Unit,
)


@stage
def verify_cuda() -> None:
    import torch

    if not torch.cuda.is_available():
        raise AcceleratorError("PyTorch cannot see a CUDA device")
    size = Unit.DECADE
    ones = torch.ones((size, size), device=TorchDevice.CUDA)
    if (ones @ ones).sum().item() != size * size * size:
        raise AcceleratorError("CUDA computation returned a wrong result")
    device = DeviceName(f"{torch.cuda.get_device_name()} (CUDA {torch.version.cuda})")
    emit(LogLevel.INFO, LogEvent.CUDA_VERIFIED, {LogField.DEVICE: device})
