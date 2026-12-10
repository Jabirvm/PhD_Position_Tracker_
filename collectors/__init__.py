"""Modular collectors for PhD_Position_Tracker."""

from collectors import (
    aas,
    inspire,
    euraxess,
    academic_jobs,
    findaphd,
    german_institutes,
    university_portals,
    other_sources,
)

COLLECTOR_MAP = {
    "aas": aas.collect,
    "inspire": inspire.collect,
    "euraxess": euraxess.collect,
    "academic_jobs": academic_jobs.collect,
    "findaphd": findaphd.collect,
    "german_institutes": german_institutes.collect,
    "university_portals": university_portals.collect,
    "other_sources": other_sources.collect,
}
