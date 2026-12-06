# app/dependencies.py
"""
TankIQ Dependencies

Pattern: Dependency injection. Routes declare what they need as parameters
(e.g. `service: EntryServiceDep`) and FastAPI builds it for each request:

    request -> database session -> repository -> service -> route

No route creates its own collaborators, so each piece can be replaced in one
place: tests swap the database through create_app(settings), and a later step
will add the logged-in user to this chain.
"""

from typing import Annotated, Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.repositories import FuelEntryRepository
from app.services import EntryService


def get_session(request: Request) -> Iterator[Session]:
    """
    One database session per request (Unit of Work).

    Everything the request changes is committed together after the route
    returns; if anything raises, all of it is rolled back.
    """
    session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# scope="function": commit right after the route returns, before the response
# is sent. With the default ("request") the commit would run after the client
# had already been told "201 Created", and a failed commit would go unnoticed.
SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def get_entry_service(session: SessionDep) -> EntryService:
    """The entry service, backed by this request's session."""
    return EntryService(FuelEntryRepository(session))


EntryServiceDep = Annotated[EntryService, Depends(get_entry_service)]
