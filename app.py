
from flask import Flask, render_template, redirect, url_for, request, session
import sqlite3
import datetime

app = Flask(__name__)
app.secret_key = "troque-esta-chave-por-algo-dificil"

DB_NAME = "cupcakes.db"

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cupcakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT NOT NULL,
            preco REAL NOT NULL,
            disponivel INTEGER NOT NULL DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_nome TEXT NOT NULL,
            cliente_email TEXT NOT NULL,
            endereco TEXT NOT NULL,
            total REAL NOT NULL,
            criado_em TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS itens_pedido (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL,
            cupcake_id INTEGER NOT NULL,
            quantidade INTEGER NOT NULL,
            preco_unit REAL NOT NULL,
            FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
            FOREIGN KEY (cupcake_id) REFERENCES cupcakes(id)
        )
    """)

    conn.commit()

    # dados iniciais
    cur.execute("SELECT COUNT(*) FROM cupcakes")
    if cur.fetchone()[0] == 0:
        cupcakes = [
            ("Chocolate Clássico",
             "Cupcake de chocolate com cobertura de brigadeiro.",
             6.50),
            ("Baunilha com Morango",
             "Massa de baunilha com recheio de morango e cobertura cremosa.",
             7.00),
            ("Red Velvet",
             "Red velvet tradicional com cobertura de cream cheese.",
             8.00),
            ("Doce de Leite",
             "Cupcake recheado com doce de leite cremoso.",
             7.50),
        ]
        cur.executemany(
            "INSERT INTO cupcakes (nome, descricao, preco, disponivel) "
            "VALUES (?, ?, ?, 1)",
            cupcakes
        )
        conn.commit()

    conn.close()

# inicializa o banco na importação do módulo
init_db()

def get_cart():
    return session.get("cart", {})

def save_cart(cart):
    session["cart"] = cart
    session.modified = True

@app.route("/")
def index():
    conn = get_db()
    cupcakes = conn.execute(
        "SELECT * FROM cupcakes WHERE disponivel = 1"
    ).fetchall()
    conn.close()
    return render_template("index.html", cupcakes=cupcakes)

@app.route("/add/<int:cupcake_id>")
def add_to_cart(cupcake_id):
    cart = get_cart()
    key = str(cupcake_id)
    cart[key] = cart.get(key, 0) + 1
    save_cart(cart)
    return redirect(url_for("cart"))

@app.route("/remove/<int:cupcake_id>")
def remove_from_cart(cupcake_id):
    cart = get_cart()
    key = str(cupcake_id)
    if key in cart:
        del cart[key]
    save_cart(cart)
    return redirect(url_for("cart"))

@app.route("/carrinho")
def cart():
    cart = get_cart()
    if not cart:
        return render_template("cart.html", items=[], total=0)

    ids = [int(cid) for cid in cart.keys()]
    placeholders = ",".join("?" for _ in ids)

    conn = get_db()
    rows = conn.execute(
        f"SELECT * FROM cupcakes WHERE id IN ({placeholders})",
        ids
    ).fetchall()
    conn.close()

    items = []
    total = 0
    for row in rows:
        qty = cart[str(row["id"])]
        subtotal = qty * row["preco"]
        total += subtotal
        items.append({
            "id": row["id"],
            "nome": row["nome"],
            "preco": row["preco"],
            "quantidade": qty,
            "subtotal": subtotal,
        })

    return render_template("cart.html", items=items, total=total)

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart = get_cart()
    if not cart:
        return redirect(url_for("index"))

    if request.method == "POST":
        nome = request.form.get("nome")
        email = request.form.get("email")
        endereco = request.form.get("endereco")

        if not nome or not email or not endereco:
            erro = "Preencha todos os campos obrigatórios."
            return render_template("checkout.html", erro=erro)

        ids = [int(cid) for cid in cart.keys()]
        placeholders = ",".join("?" for _ in ids)

        conn = get_db()
        rows = conn.execute(
            f"SELECT * FROM cupcakes WHERE id IN ({placeholders})",
            ids
        ).fetchall()

        total = 0
        for row in rows:
            qty = cart[str(row["id"])]
            total += qty * row["preco"]

        cur = conn.cursor()
        cur.execute(
            "INSERT INTO pedidos "
            "(cliente_nome, cliente_email, endereco, total, criado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (nome, email, endereco, total,
             datetime.datetime.now().isoformat(timespec="seconds"))
        )
        pedido_id = cur.lastrowid

        for row in rows:
            qty = cart[str(row["id"])]
            cur.execute(
                "INSERT INTO itens_pedido "
                "(pedido_id, cupcake_id, quantidade, preco_unit) "
                "VALUES (?, ?, ?, ?)",
                (pedido_id, row["id"], qty, row["preco"])
            )

        conn.commit()
        conn.close()

        save_cart({})
        return redirect(url_for("confirmacao", pedido_id=pedido_id))

    return render_template("checkout.html", erro=None)

@app.route("/confirmacao/<int:pedido_id>")
def confirmacao(pedido_id):
    conn = get_db()
    pedido = conn.execute(
        "SELECT * FROM pedidos WHERE id = ?",
        (pedido_id,)
    ).fetchone()

    itens = conn.execute("""
        SELECT i.quantidade, i.preco_unit, c.nome
        FROM itens_pedido i
        JOIN cupcakes c ON c.id = i.cupcake_id
        WHERE i.pedido_id = ?
    """, (pedido_id,)).fetchall()

    conn.close()
    return render_template(
        "confirmacao.html",
        pedido=pedido,
        itens=itens
    )

if __name__ == "__main__":
    app.run(debug=True)
