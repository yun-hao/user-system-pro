#业务异常
class StorageError(Exception):
    """存储层异常"""
    def __init__(self, message):
        super().__init__(message)

class UserNotFoundError(Exception):
    """用户没找到异常"""
    def __init__(self, user_id):
        super().__init__(f"User {user_id} not found")

class TaskNotFoundError(Exception):
    """任务没找到异常"""
    def __init__(self, task_id):
        super().__init__(f"Task {task_id} not found")

class ValidationError(Exception):
    """校验异常"""
    def __init__(self, message):
        super().__init__(message)


class MissingAgentApiKeyError(Exception):
    """当前模型提供商缺少 API Key。"""

class UnsupportedAgentProviderError(Exception):
    """当前配置的模型提供商不受支持"""