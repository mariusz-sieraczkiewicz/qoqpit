"""Resolve a session's worker and the host that owns its worktree."""

from pathlib import Path, PurePath
from typing import TYPE_CHECKING

from qoqpit.kernel import worktrees
from qoqpit.kernel.container_git import GitNotice
from qoqpit.kernel.container_place import ContainerPlace
from qoqpit.kernel.places import Place, PlaceError
from qoqpit.kernel.session_records import SessionRecord, refused

if TYPE_CHECKING:
    from qoqpit.kernel.sessions import Sessions


def worktree_host(place: Place) -> Place:
    return place.host if isinstance(place, ContainerPlace) else place


async def plain_folder(sessions: "Sessions", host: Place, folder: str) -> str:
    """The real path of `folder`, for a container session that works in it as it is. Refused
    for a Git repository, which is worked on in a worktree, and for a folder that would give
    the session the whole home folder or Qoqpit's own data."""
    try:
        path = str(await worktrees.physical_folder(host, folder))
    except (OSError, PlaceError, worktrees.WorktreeError) as error:
        raise refused(f"the folder {folder} could not be opened") from error
    try:
        await worktrees.repository(host, path)
    except worktrees.WorktreeError:
        pass
    else:
        raise refused("a container session in a Git repository needs a separate Git worktree")
    if _holds(Path(path), Path.home()):
        raise refused("a container session cannot be given the whole home folder")
    data = sessions.data
    if data is not None and (_holds(Path(path), data) or _holds(data, Path(path))):
        raise refused("a container session cannot be given Qoqpit's own data folder")
    return path


def _holds(outer: Path, inner: Path) -> bool:
    """Whether `inner` is `outer` or lies in it, told by the folders themselves and not by how
    their paths are spelled, since a disk may read a path without regard to case."""
    inner = inner.resolve()
    return outer.exists() and any(
        each.exists() and outer.samefile(each) for each in (inner, *inner.parents)
    )


def git_notice(sessions: "Sessions", record: SessionRecord) -> GitNotice:
    async def report(tip: str, message: str) -> None:
        await sessions.chats.notice(record.id, message, key=f"container-git-{tip}")

    return report


async def session_worker(
    sessions: "Sessions", place: Place, record: SessionRecord, *, launch: bool = False
) -> Place | None:
    if not isinstance(place, ContainerPlace):
        return place
    tree = record.worktree
    return await place.acquire(
        record.id,
        PurePath(record.folder) if tree is None else place.git(record.id, tree),
        sessions.tasks(),
        git_notice(sessions, record),
        launch=launch,
    )


async def launch_worker(sessions: "Sessions", place: Place, record: SessionRecord) -> Place:
    worker = await session_worker(sessions, place, record, launch=True)
    if worker is None:
        raise PlaceError("The session container did not start.")
    if isinstance(place, ContainerPlace):
        state = await worker.state()
        if not state.reachable:
            raise PlaceError(state.reason or "The container worker could not start.")
    return worker


async def release(sessions: "Sessions", place: Place, record: SessionRecord) -> None:
    if isinstance(place, ContainerPlace):
        await place.release(record.id, record.worktree, git_notice(sessions, record))
