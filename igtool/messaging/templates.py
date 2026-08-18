"""
Message template manager and renderer.
Supports only authorized variables: {username}, {campaign}, {keyword}.
"""
from __future__ import annotations

import re
from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import Template
from igtool.security.security import validate_template_content

# ─────────────────────────── CRUD ───────────────────────────

def create_template(
    session: Session,
    name: str,
    content: str,
    description: Optional[str] = None,
) -> Template:
    """Create a new template after validating content."""
    valid, err = validate_template_content(content)
    if not valid:
        raise ValueError(f"Invalid template content: {err}")

    tmpl = Template(name=name.strip(), content=content, description=description)
    session.add(tmpl)
    session.commit()
    session.refresh(tmpl)
    return tmpl


def list_templates(session: Session) -> list[Template]:
    return session.query(Template).order_by(Template.name).all()


def get_template(session: Session, template_id: int) -> Optional[Template]:
    return session.get(Template, template_id)


def update_template(
    session: Session,
    template_id: int,
    name: Optional[str] = None,
    content: Optional[str] = None,
    description: Optional[str] = None,
) -> Optional[Template]:
    tmpl = get_template(session, template_id)
    if not tmpl:
        return None
    if name is not None:
        tmpl.name = name.strip()
    if content is not None:
        valid, err = validate_template_content(content)
        if not valid:
            raise ValueError(f"Invalid template content: {err}")
        tmpl.content = content
    if description is not None:
        tmpl.description = description
    session.commit()
    session.refresh(tmpl)
    return tmpl


def delete_template(session: Session, template_id: int) -> bool:
    tmpl = get_template(session, template_id)
    if not tmpl:
        return False
    session.delete(tmpl)
    session.commit()
    return True


def duplicate_template(session: Session, template_id: int) -> Optional[Template]:
    tmpl = get_template(session, template_id)
    if not tmpl:
        return None
    new_tmpl = Template(
        name=f"{tmpl.name} (copy)",
        content=tmpl.content,
        description=tmpl.description,
    )
    session.add(new_tmpl)
    session.commit()
    session.refresh(new_tmpl)
    return new_tmpl


def search_templates(session: Session, query: str) -> list[Template]:
    return (
        session.query(Template)
        .filter(Template.name.ilike(f"%{query}%"))
        .all()
    )


# ─────────────────────────── Rendering ──────────────────────

def render_template(
    template: Template,
    username: str,
    campaign_name: str = "",
    keyword: str = "",
) -> str:
    """
    Render a template by substituting allowed variables.
    Raises ValueError if any unknown variable remains.
    """
    result = template.content
    result = result.replace("{username}", username)
    result = result.replace("{campaign}", campaign_name)
    result = result.replace("{keyword}", keyword)
    # Check no unknown variables remain
    remaining = re.findall(r"\{[^}]+\}", result)
    if remaining:
        raise ValueError(f"Unresolved template variables: {', '.join(remaining)}")
    return result


def preview_template(
    template: Template,
    sample_username: str = "sample_user",
    campaign_name: str = "Sample Campaign",
    keyword: str = "startup",
) -> str:
    """Return a rendered preview with sample data."""
    return render_template(
        template,
        username=sample_username,
        campaign_name=campaign_name,
        keyword=keyword,
    )


def get_template_variables(template: Template) -> list[str]:
    """Return list of variables used in the template."""
    return re.findall(r"\{[^}]+\}", template.content)
