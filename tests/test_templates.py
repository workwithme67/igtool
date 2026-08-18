"""Tests for message templates."""
from __future__ import annotations

import pytest

from igtool.messaging.templates import (
    create_template,
    delete_template,
    duplicate_template,
    get_template,
    get_template_variables,
    list_templates,
    preview_template,
    render_template,
    search_templates,
    update_template,
)


def test_create_template(session):
    t = create_template(session, "Outreach", "Hi {username}, check this out!")
    assert t.id is not None
    assert t.name == "Outreach"


def test_create_template_invalid_variable_raises(session):
    with pytest.raises(ValueError, match="Unknown template variables"):
        create_template(session, "Bad", "Hi {email}!")


def test_list_templates(session):
    create_template(session, "T1", "Content 1")
    create_template(session, "T2", "Content 2")
    templates = list_templates(session)
    assert len(templates) == 2


def test_get_template(session):
    t = create_template(session, "Find Me", "Hello {username}")
    found = get_template(session, t.id)
    assert found is not None


def test_update_template(session):
    t = create_template(session, "Original", "Hi {username}")
    updated = update_template(session, t.id, name="Updated", content="Hello {username}!")
    assert updated.name == "Updated"
    assert updated.content == "Hello {username}!"


def test_delete_template(session):
    t = create_template(session, "ToDelete", "Content")
    delete_template(session, t.id)
    assert list_templates(session) == []


def test_duplicate_template(session):
    t = create_template(session, "Original", "Hi {username}")
    dup = duplicate_template(session, t.id)
    assert dup.name == "Original (copy)"
    assert dup.content == t.content


def test_search_templates(session):
    create_template(session, "Startup Outreach", "Hi {username}")
    create_template(session, "SaaS Pitch", "Hello {username}")
    results = search_templates(session, "Startup")
    assert len(results) == 1
    assert results[0].name == "Startup Outreach"


def test_render_template(session):
    t = create_template(session, "Render Test", "Hi {username}, from {campaign}!")
    rendered = render_template(t, username="alice", campaign_name="Test Campaign")
    assert rendered == "Hi alice, from Test Campaign!"


def test_render_template_all_variables(session):
    t = create_template(session, "All Vars", "{username} {campaign} {keyword}")
    rendered = render_template(t, username="bob", campaign_name="C1", keyword="saas")
    assert rendered == "bob C1 saas"


def test_preview_template(session):
    t = create_template(session, "Preview", "Hi {username}!")
    preview = preview_template(t, sample_username="test_user")
    assert "test_user" in preview


def test_get_template_variables(session):
    t = create_template(session, "Vars Test", "{username} and {campaign}")
    variables = get_template_variables(t)
    assert "{username}" in variables
    assert "{campaign}" in variables
