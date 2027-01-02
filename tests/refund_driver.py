"""Execute acceptance steps in one isolated shop per case."""

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from copy import deepcopy
from importlib import import_module

Record = dict[str, object]
Handlers = Mapping[str, Callable[[Record], Record]]
OpenCase = Callable[[Record], AbstractContextManager[Handlers]]


def _open_case(initial: Record) -> AbstractContextManager[Handlers]:
    # The Odoo adapter owns fixture creation, actor selection and rollback.
    factory: OpenCase = import_module("refund_odoo_case").open_case
    return factory(initial)


def run_case(initial: Record, actions: list[Record]) -> list[Record]:
    """Dispatch by 'do'. Handlers receive all other fields, including 'as'."""
    snapshots: list[Record] = []
    with _open_case(deepcopy(initial)) as handlers:
        for index, action in enumerate(actions, start=1):
            params = deepcopy(action)
            name = params.pop("do", None)
            if not isinstance(name, str) or name not in handlers:
                raise ValueError(f"Step {index}: unsupported action {name!r}")
            try:
                observed = handlers[name](params)
                snapshots.append(deepcopy(observed))
            except Exception as exc:
                exc.add_note(f"Refund step {index}: {name}")
                raise
    return snapshots
