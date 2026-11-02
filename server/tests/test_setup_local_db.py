from tools import setup_local_db


def test_render_env_fills_values_and_keeps_other_lines():
    example = "# chu thich\nDATABASE_URL=old\nJWT_SECRET_KEY=\nCORS_ORIGINS=http://a\n# OTHER=\n"

    result = setup_local_db.render_env(
        example,
        {"DATABASE_URL": r"postgresql+psycopg://u:p\1@h:1/d", "JWT_SECRET_KEY": "jwt-value"},
    )

    assert result == (
        "# chu thich\n"
        "DATABASE_URL=postgresql+psycopg://u:p\\1@h:1/d\n"
        "JWT_SECRET_KEY=jwt-value\n"
        "CORS_ORIGINS=http://a\n"
        "# OTHER=\n"
    )


def test_refuses_to_overwrite_existing_env_without_asking_password(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    env_path.write_text("giu nguyen", encoding="utf-8")
    monkeypatch.setattr(setup_local_db, "ENV_PATH", env_path)

    def fail_if_asked(_prompt):
        raise AssertionError("Không được hỏi mật khẩu khi đã có .env")

    monkeypatch.setattr(setup_local_db.getpass, "getpass", fail_if_asked)

    assert setup_local_db.main([]) == 1
    assert env_path.read_text(encoding="utf-8") == "giu nguyen"
