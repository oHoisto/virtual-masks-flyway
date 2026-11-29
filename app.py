import os

import click
import psycopg
from flask import Flask, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]


def connect_db():
    return psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="masks",
        user="masks_app",
        password=os.environ["POSTGRES_PASSWORD"],
    )


@app.cli.command("create-user")
@click.argument("username")
@click.password_option()
def create_user(username, password):
    with connect_db() as db:
        user = db.execute(
            """
            INSERT INTO app_users (username, password_hash)
            VALUES (%s, %s)
            ON CONFLICT (username) DO NOTHING
            RETURNING id
            """,
            (username, generate_password_hash(password)),
        ).fetchone()

    click.echo("Пользователь создан." if user else "Такой логин уже существует.")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        with connect_db() as db:
            user = db.execute(
                "SELECT id, password_hash FROM app_users WHERE username = %s",
                (request.form["username"],),
            ).fetchone()

        if user and check_password_hash(user[1], request.form["password"]):
            session.clear()
            session["user_id"] = user[0]
            return redirect(url_for("catalog"))

        error = "Неверный логин или пароль."

    return render_template_string("""
        <!doctype html>
        <meta charset="utf-8">
        <title>Вход</title>
        <h1>Вход в каталог масок</h1>
        <form method="post">
            <p><label>Логин <input name="username" required></label></p>
            <p><label>Пароль <input type="password" name="password" required></label></p>
            <button>Войти</button>
        </form>
        <p>{{ error }}</p>
    """, error=error)


@app.route("/", methods=["GET", "POST"])
def catalog():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]
    regions = ("Не указана", "Глаза", "Нос", "Рот", "Всё лицо")
    only_favorites = request.args.get("favorites") == "1"
    error = ""

    with connect_db() as db:
        if request.method == "POST":
            name = request.form["name"].strip()
            region = request.form.get("face_region", "Не указана")

            if 1 <= len(name) <= 100 and region in regions:
                db.execute(
                    """
                    INSERT INTO masks (user_id, name, face_region)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, name, region),
                )
                return redirect(url_for("catalog"))

            error = "Проверьте название маски и область наложения."

        masks = db.execute(
            """
            SELECT m.id, m.name, m.face_region, f.mask_id IS NOT NULL
            FROM masks AS m
            LEFT JOIN favorites AS f
                ON f.mask_id = m.id AND f.user_id = m.user_id
            WHERE m.user_id = %s
              AND (%s = FALSE OR f.mask_id IS NOT NULL)
            ORDER BY m.id
            """,
            (user_id, only_favorites),
        ).fetchall()

    return render_template_string("""
        <!doctype html>
        <meta charset="utf-8">
        <title>Каталог масок</title>
        <h1>{{ "Избранные маски" if only_favorites else "Мои виртуальные маски" }}</h1>

        <p>
            <a href="{{ url_for('catalog') }}">Все маски</a> |
            <a href="{{ url_for('catalog', favorites=1) }}">Избранное</a>
        </p>

        {% if not only_favorites %}
            <form method="post">
                <label>Название <input name="name" maxlength="100" required></label>
                <label>Область наложения
                    <select name="face_region">
                        {% for region in regions %}
                            <option>{{ region }}</option>
                        {% endfor %}
                    </select>
                </label>
                <button>Добавить</button>
            </form>
        {% endif %}

        <p>{{ error }}</p>
        <ul>
            {% for mask_id, name, region, is_favorite in masks %}
                <li>
                    {{ name }} — {{ region }}
                    <form method="post"
                          action="{{ url_for('set_favorite', mask_id=mask_id) }}"
                          style="display:inline">
                        <input type="hidden" name="view"
                               value="{{ 'favorites' if only_favorites else 'all' }}">
                        {% if is_favorite %}
                            <button name="action" value="remove">Убрать из избранного</button>
                        {% else %}
                            <button name="action" value="add">В избранное</button>
                        {% endif %}
                    </form>
                </li>
            {% else %}
                <li>{{ "В избранном пока пусто." if only_favorites else "Каталог пока пуст." }}</li>
            {% endfor %}
        </ul>

        <form method="post" action="/logout">
            <button>Выйти</button>
        </form>
    """, masks=masks, regions=regions, only_favorites=only_favorites, error=error)


@app.post("/masks/<int:mask_id>/favorite")
def set_favorite(mask_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]
    action = request.form.get("action")

    with connect_db() as db:
        if action == "add":
            db.execute(
                """
                INSERT INTO favorites (user_id, mask_id)
                SELECT user_id, id FROM masks
                WHERE id = %s AND user_id = %s
                ON CONFLICT DO NOTHING
                """,
                (mask_id, user_id),
            )
        elif action == "remove":
            db.execute(
                "DELETE FROM favorites WHERE user_id = %s AND mask_id = %s",
                (user_id, mask_id),
            )

    if request.form.get("view") == "favorites":
        return redirect(url_for("catalog", favorites=1))
    return redirect(url_for("catalog"))


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))