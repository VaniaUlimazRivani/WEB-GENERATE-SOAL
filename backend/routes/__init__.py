"""Blueprint REST API backend."""

from backend.routes.auth import auth_bp
from backend.routes.drafts import drafts_bp
from backend.routes.existing_questions import existing_bp
from backend.routes.icons import icons_bp
from backend.routes.jobs import jobs_bp
from backend.routes.models import models_bp
from backend.routes.packages import packages_bp
from backend.routes.settings import settings_bp

ALL_BLUEPRINTS = [
    auth_bp,
    packages_bp,
    jobs_bp,
    drafts_bp,
    icons_bp,
    existing_bp,
    settings_bp,
    models_bp,
]
