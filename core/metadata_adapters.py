"""Adapters return candidates, never confirm identities or write catalog data."""
from urllib.error import HTTPError
from fastapi import HTTPException
from .communication import Temporary
from .metadata_manager import Result
from . import providers

def musicbrainz(operation, query):
    try:
        hits, unique = providers.search(operation, query)
        return Result('review', hits) if hits else Result('missing')
    except Temporary as exc:
        return Result('temporary', retry=exc.retry)
    except HTTPError as exc:
        if exc.code == 404:
            return Result('missing')
        if exc.code in (401, 403):
            return Result('auth')
        return Result('temporary')
    except HTTPException as exc:
        return Result('temporary' if exc.status_code >= 500 else 'invalid')
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return Result('invalid')
