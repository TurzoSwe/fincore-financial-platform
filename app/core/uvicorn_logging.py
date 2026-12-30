from app.core.logging import JsonFormatter


class UvicornJsonFormatter(JsonFormatter):
    def format(self, record):
        log_entry = super().format(record)
        return log_entry
