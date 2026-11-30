class AppError(Exception):
    status_code: int = 500
    detail: str = "Beklenmeyen bir hata oluştu."

    def __init__(self, detail: str | None = None, status_code: int | None = None):
        if detail is not None:
            self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.detail)


class EmailAlreadyExistsError(AppError):
    status_code = 409
    detail = "Bu email zaten kayıtlı."


class UserNotFoundError(AppError):
    status_code = 404
    detail = "Kullanıcı bulunamadı"


class DocumentNotFoundError(AppError):
    status_code = 404
    detail = "Döküman bulunamadı"


class TicketNotFoundError(AppError):
    status_code = 404
    detail = "Ticket bulunamadı"


class ConversationNotFoundError(AppError):
    status_code = 404
    detail = "Conversation bulunamadı"
