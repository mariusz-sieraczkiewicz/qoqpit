"""The contribution kinds accepted by plugin manifests."""

from typing import Any

from qoqpit.kernel.agent_kinds import AGENT_KINDS
from qoqpit.kernel.copy_destinations import COPY_DESTINATIONS
from qoqpit.kernel.harnesses import HARNESSES
from qoqpit.kernel.indicators import INDICATORS
from qoqpit.kernel.kinds import Kind
from qoqpit.kernel.model_sources import MODEL_SOURCES
from qoqpit.kernel.place_lifecycle import LIFECYCLE_PROVIDERS
from qoqpit.kernel.places import PLACES
from qoqpit.kernel.problems import PROBLEMS
from qoqpit.kernel.request_guards import REQUEST_GUARDS
from qoqpit.kernel.screens import SCREENS
from qoqpit.kernel.setup_lines import SETUP
from qoqpit.kernel.skills import SKILLS
from qoqpit.kernel.voice_engines import VOICE_ENGINES

KINDS: dict[str, Kind[Any]] = {
    kind.name: kind
    for kind in (
        AGENT_KINDS,
        SKILLS,
        PLACES,
        LIFECYCLE_PROVIDERS,
        HARNESSES,
        MODEL_SOURCES,
        SCREENS,
        COPY_DESTINATIONS,
        INDICATORS,
        PROBLEMS,
        SETUP,
        VOICE_ENGINES,
        REQUEST_GUARDS,
    )
}
