from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user_model import UserPreferences
from app.schemas.preference_schema import PreferencesResponse


def get_preferences(db: Session, user_id: int) -> PreferencesResponse:
    preferences = db.get(UserPreferences, user_id)
    if preferences is None:
        return PreferencesResponse()
    return PreferencesResponse(fuel_type=preferences.fuel_type, radius_km=preferences.radius_km)


def save_preferences(db: Session, user_id: int, choices: PreferencesResponse) -> PreferencesResponse:
    preferences = db.get(UserPreferences, user_id)
    if preferences is None:
        preferences = UserPreferences(user_id=user_id)
        db.add(preferences)
        try:
            db.flush()
        except IntegrityError:
            # Two tabs may save the first preference record at the same time.
            db.rollback()
            preferences = db.get(UserPreferences, user_id)
            if preferences is None:
                raise
    preferences.fuel_type = choices.fuel_type
    preferences.radius_km = choices.radius_km
    db.commit()
    return choices
