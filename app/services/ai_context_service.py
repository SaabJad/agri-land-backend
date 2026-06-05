from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Sequence

from sqlalchemy import inspect as sqlalchemy_inspect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import DiagnosisMessage, DiagnosisSession, Farm, Plot, User
from app.services.cache_service import (
    build_context_cache_key,
    get_cached_json,
    set_cached_json,
)

EXCLUDED_USER_FIELDS = {"hashed_password"}
EXCLUDED_MODEL_FIELDS = {"hashed_password"}


class AIContextError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass
class ContextSelection:
    user: User
    farms: List[Farm]
    diagnosis_sessions: List[DiagnosisSession]
    scope: Dict[str, Optional[int]]


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _sanitize_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    return value


def _serialize_model(instance: Any, excluded_fields: Optional[set[str]] = None) -> Dict[str, Any]:
    mapper = sqlalchemy_inspect(instance.__class__)
    excluded = excluded_fields or set()
    payload: Dict[str, Any] = {}

    for column in mapper.columns:
        key = column.key
        if key in excluded or key in EXCLUDED_MODEL_FIELDS:
            continue
        payload[key] = _sanitize_value(getattr(instance, key))

    return payload


def _serialize_message(message: DiagnosisMessage) -> Dict[str, Any]:
    return _serialize_model(message)


def _serialize_diagnosis_session(session: DiagnosisSession) -> Dict[str, Any]:
    payload = _serialize_model(session)
    payload["messages"] = [_serialize_message(message) for message in session.messages]
    return payload


def flatten_available_fields(payload: Any, prefix: str = "") -> List[str]:
    paths: List[str] = []

    if isinstance(payload, dict):
        for key, value in payload.items():
            next_prefix = f"{prefix}.{key}" if prefix else key
            paths.extend(flatten_available_fields(value, next_prefix))
        return paths

    if isinstance(payload, list):
        for index, value in enumerate(payload):
            next_prefix = f"{prefix}[{index}]"
            paths.extend(flatten_available_fields(value, next_prefix))
        return paths

    if payload is not None and prefix:
        paths.append(prefix)

    return paths


def assemble_context_payload(
    user: User,
    farms: Sequence[Farm],
    diagnosis_sessions: Sequence[DiagnosisSession],
    scope: Dict[str, Optional[int]],
) -> Dict[str, Any]:
    serialized_user = _serialize_model(user, EXCLUDED_USER_FIELDS)
    sessions_by_plot_id: Dict[int, List[DiagnosisSession]] = {}
    for session in diagnosis_sessions:
        sessions_by_plot_id.setdefault(session.plot_id, []).append(session)

    serialized_farms: List[Dict[str, Any]] = []
    for farm in farms:
        farm_payload = _serialize_model(farm)
        serialized_plots: List[Dict[str, Any]] = []

        for plot in list(getattr(farm, "plots", []) or []):
            plot_payload = _serialize_model(plot)
            plot_sessions = sessions_by_plot_id.get(plot.id, [])
            if plot_sessions:
                plot_payload["diagnosis_sessions"] = [
                    _serialize_diagnosis_session(session) for session in plot_sessions
                ]
            serialized_plots.append(plot_payload)

        farm_payload["plots"] = serialized_plots
        serialized_farms.append(farm_payload)

    context = {
        "scope": scope,
        "user": serialized_user,
        "farms": serialized_farms,
    }
    context["available_fields"] = sorted(set(flatten_available_fields(context)))
    return context


async def _load_user_with_farms(db: AsyncSession, user_id: int) -> User:
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms).selectinload(Farm.plots))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise AIContextError(f"User with id {user_id} not found", status_code=404)
    return user


def _resolve_selection(
    user: User,
    farm_id: Optional[int],
    plot_id: Optional[int],
) -> tuple[List[Farm], List[Plot]]:
    farms = list(user.farms or [])

    if farm_id is not None:
        farms = [farm for farm in farms if farm.id == farm_id]
        if not farms:
            raise AIContextError(
                f"Farm with id {farm_id} was not found for user {user.id}",
                status_code=404,
            )

    plots: List[Plot] = []
    for farm in farms:
        plots.extend(list(farm.plots or []))

    if plot_id is not None:
        matching = [plot for plot in plots if plot.id == plot_id]
        if not matching:
            raise AIContextError(
                f"Plot with id {plot_id} was not found for user {user.id}",
                status_code=404,
            )
        selected_plot = matching[0]
        farms = [farm for farm in farms if farm.id == selected_plot.farm_id]
        plots = [selected_plot]

    return farms, plots


async def _load_diagnosis_sessions(
    db: AsyncSession,
    plot_ids: List[int],
    diagnosis_session_id: Optional[int],
) -> List[DiagnosisSession]:
    if diagnosis_session_id is not None:
        result = await db.execute(
            select(DiagnosisSession)
            .options(selectinload(DiagnosisSession.messages))
            .where(DiagnosisSession.id == diagnosis_session_id)
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise AIContextError(
                f"Diagnosis session with id {diagnosis_session_id} not found",
                status_code=404,
            )
        if plot_ids and session.plot_id not in plot_ids:
            raise AIContextError(
                "Diagnosis session does not belong to the selected user/farm/plot scope",
                status_code=403,
            )
        return [session]

    if not plot_ids:
        return []

    result = await db.execute(
        select(DiagnosisSession)
        .options(selectinload(DiagnosisSession.messages))
        .where(DiagnosisSession.plot_id.in_(plot_ids))
        .order_by(DiagnosisSession.created_at.desc(), DiagnosisSession.id.desc())
    )
    return list(result.scalars().all())


def _narrow_scope_from_session(
    farms: List[Farm],
    session: DiagnosisSession,
) -> tuple[List[Farm], List[Plot]]:
    narrowed_farms: List[Farm] = []
    narrowed_plots: List[Plot] = []

    for farm in farms:
        matching_plots = [plot for plot in list(farm.plots or []) if plot.id == session.plot_id]
        if matching_plots:
            farm.plots = matching_plots
            narrowed_farms.append(farm)
            narrowed_plots.extend(matching_plots)
            break

    return narrowed_farms or farms, narrowed_plots


async def build_ai_context(
    db: AsyncSession,
    user_id: int,
    farm_id: Optional[int] = None,
    plot_id: Optional[int] = None,
    diagnosis_session_id: Optional[int] = None,
    use_cache: bool = True,
) -> Dict[str, Any]:
    cache_key = build_context_cache_key(user_id, farm_id, plot_id, diagnosis_session_id)
    if use_cache:
        cached = await get_cached_json(cache_key)
        if cached is not None:
            return cached

    user = await _load_user_with_farms(db, user_id)
    farms, plots = _resolve_selection(user, farm_id, plot_id)
    plot_ids = [plot.id for plot in plots]
    diagnosis_sessions = await _load_diagnosis_sessions(db, plot_ids, diagnosis_session_id)

    if diagnosis_session_id is not None and diagnosis_sessions:
        farms, plots = _narrow_scope_from_session(farms, diagnosis_sessions[0])

    scope = {
        "user_id": user_id,
        "farm_id": farm_id if farm_id is not None else (farms[0].id if len(farms) == 1 else None),
        "plot_id": plot_id if plot_id is not None else (plots[0].id if len(plots) == 1 else None),
        "diagnosis_session_id": diagnosis_session_id,
    }

    context = assemble_context_payload(user, farms, diagnosis_sessions, scope)
    if use_cache:
        await set_cached_json(cache_key, context)
    return context


def collect_scalar_sources(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []

    def walk(value: Any, path: str = "") -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                next_path = f"{path}.{key}" if path else key
                walk(item, next_path)
            return

        if isinstance(value, list):
            for index, item in enumerate(value):
                next_path = f"{path}[{index}]"
                walk(item, next_path)
            return

        if value is not None and path:
            tokens = {
                token
                for token in re.split(r"[\[\]\._]+", path.lower())
                if token
            }
            entries.append({"path": path, "value": value, "tokens": tokens})

    walk(context)
    return entries
