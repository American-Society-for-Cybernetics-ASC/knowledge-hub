from abc import abstractmethod
from utils import BaseModel
from mailing_list.model import MailingList


class MailingListProviderInterface(BaseModel):
    """
    Abstract interface for mailing list providers.
    Implemented by GoogleWorkspaceService
    Allows the mailing list provider to be swapped out independently of the rest of the platform
    """

    @abstractmethod
    def get_by_email(self, email: str) -> MailingList | None:
        """returns all mailing lists"""
        ...

    @abstractmethod
    def get_members(self, mailing_list: MailingList) -> list[str]:
        ...
        
    @abstractmethod
    def add_user(self, email: str, mailing_list: MailingList) -> None:
        """
        Adds a user to a mailing list.
        """
        ...

    @abstractmethod
    def remove_user(self, email: str, mailing_list: MailingList) -> None:
        """Remove a user from a mailing list"""
        ...
