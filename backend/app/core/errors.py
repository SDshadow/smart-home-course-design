class DomainError(Exception):
    """Base error for business/domain failures."""

    status_code = 400

    def __init__(self, message: str, *, code: str = "domain_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class NotFoundError(DomainError):
    status_code = 404

    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(message, code="not_found")


class ValidationError(DomainError):
    status_code = 422

    def __init__(self, message: str) -> None:
        super().__init__(message, code="validation_error")


class ConflictError(DomainError):
    status_code = 409

    def __init__(self, message: str = "数据版本冲突，请刷新后重试") -> None:
        super().__init__(message, code="conflict")


class PermissionDeniedError(DomainError):
    status_code = 403

    def __init__(self, message: str = "没有权限执行该操作") -> None:
        super().__init__(message, code="forbidden")


class DeviceOfflineError(DomainError):
    status_code = 409

    def __init__(self, message: str = "设备离线") -> None:
        super().__init__(message, code="device_offline")


class CommandTimeoutError(DomainError):
    status_code = 504

    def __init__(self, message: str = "设备响应超时") -> None:
        super().__init__(message, code="command_timeout")
