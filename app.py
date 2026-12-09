import os
import db
from flask import Flask, render_template, abort, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "cafe-calle-ocho-secret-key"

app.config["DATABASE"] = os.path.join(app.instance_path, "cafe.sqlite")
os.makedirs(app.instance_path, exist_ok=True)

db.init_app(app)


# Sample menu data for Café Calle Ocho
SAMPLE_ITEMS = [
    {
        "id": 1,
        "name": "Café con leche",
        "category": "Drinks",
        "price_cents": 350,
        "description": "Traditional Cuban coffee with steamed milk."
    },
    {
        "id": 2,
        "name": "Cuban Sandwich",
        "category": "Food",
        "price_cents": 850,
        "description": "A delicious Cuban sandwich with ham and cheese."
    },
    {
        "id": 3,
        "name": "Guava Pastry",
        "category": "Snacks",
        "price_cents": 300,
        "description": "Sweet pastry filled with guava."
    },
    {
        "id": 4,
        "name": "Cortadito",
        "category": "Drinks",
        "price_cents": 275,
        "description": "Strong Cuban espresso with a little steamed milk."
    },
    {
        "id": 5,
        "name": "Empanada",
        "category": "Food",
        "price_cents": 450,
        "description": "A tasty pastry with a savory filling."
    },
    {
        "id": 6,
        "name": "Tres Leches Cake",
        "category": "Desserts",
        "price_cents": 500,
        "description": "A soft cake made with three kinds of milk."
    }
]

# Sample orders for the kitchen board and order history
SAMPLE_ORDERS = [
    {
        "id": 1001,
        "customer": "Maria",
        "items": "Café con leche, Cuban Sandwich",
        "pickup_time": "12:30 PM",
        "status": "Preparing",
        "total_cents": 1200
    },
    {
        "id": 1002,
        "customer": "Carlos",
        "items": "Guava Pastry, Cortadito",
        "pickup_time": "1:00 PM",
        "status": "Ready",
        "total_cents": 575
    },
    {
        "id": 1003,
        "customer": "Sofia",
        "items": "Empanada, Tres Leches Cake",
        "pickup_time": "1:30 PM",
        "status": "Completed",
        "total_cents": 950
    }
]


# Home page
@app.route("/")
def index():
    return render_template("index.html")



# Menu page showing available menu items from SQLite
@app.route("/menu")
def menu():
    database = db.get_db()

    items = database.execute(
        "SELECT id, name, category, price_cents FROM menu_items WHERE available = 1 ORDER BY name"
    ).fetchall()

    return render_template("menu.html", items=items)




# Details page for one menu item
@app.route("/menu/<int:item_id>")
def item_detail(item_id):
    database = db.get_db()

    item = database.execute(
        "SELECT * FROM menu_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if item is None:
        abort(404)

    return render_template("item.html", item=item)




# Place an order page
@app.route("/order/new", methods=["GET", "POST"])
def new_order():
    database = db.get_db()

    items = database.execute(
        """
        SELECT id, name, category, price_cents
        FROM menu_items
        WHERE available = 1
        ORDER BY name
        """
    ).fetchall()

    errors = []

    if request.method == "POST":
        quantity = request.form.get("quantity", type=int)

        if quantity is None or quantity < 1 or quantity > 20:
            errors.append("Quantity must be between 1 and 20.")

        if errors:
            return render_template(
                "order_new.html",
                items=items,
                errors=errors
            )

    return render_template(
        "order_new.html",
        items=items,
        errors=errors
    )



# Kitchen staff board
@app.route("/kitchen")
def kitchen():
    database = db.get_db()
    database.execute(
        """
        UPDATE orders
        SET status = CASE
            WHEN status = 'Pending' THEN 'received'
            WHEN status = 'Preparing' THEN 'preparing'
            WHEN status = 'Ready' THEN 'ready'
            WHEN status = 'Completed' THEN 'picked up'
            ELSE status
        END
        WHERE status IN ('Pending', 'Preparing', 'Ready', 'Completed')
        """
    )
    database.commit()
    orders = database.execute(
        """
        SELECT
            orders.id,
            orders.customer_name AS customer,
            GROUP_CONCAT(
                menu_items.name || ' (x' || order_items.quantity || ')',
                ', '
            ) AS items,
            orders.notes AS pickup_time,
            orders.status
        FROM orders
        LEFT JOIN order_items
            ON orders.id = order_items.order_id
        LEFT JOIN menu_items
            ON order_items.menu_item_id = menu_items.id
        GROUP BY orders.id
        ORDER BY orders.id
        """
    ).fetchall()

    return render_template("kitchen.html", orders=orders)
# Update order status
@app.route("/orders/<int:order_id>/status", methods=["POST"])
def update_order_status(order_id):
    database = db.get_db()

    order = database.execute(
        "SELECT status FROM orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    if order is None:
        abort(404)

    allowed_transitions = {
        "received": "preparing",
        "preparing": "ready",
        "ready": "picked up"
    }

    next_status = request.form.get("status")

    if allowed_transitions.get(order["status"]) != next_status:
        flash("Invalid order status change.")
        return redirect(url_for("kitchen"))

    database.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (next_status, order_id)
    )
    database.commit()

    flash(f"Order #{order_id} status updated to {next_status}.")

    return redirect(url_for("kitchen"))
# Order history page
@app.route("/orders")
def orders():
    return render_template("orders.html", orders=SAMPLE_ORDERS)


# Original Week 1 about page
@app.route("/about")
def about():
    return "Welcome to Café Calle Ocho in Little Havana!"
# Validate menu item information
def validate_item(name, category, price_cents):
    errors = []

    if not name:
        errors.append("Menu item name is required.")

    if price_cents is None or price_cents <= 0:
        errors.append("Price must be greater than $0.")

    elif price_cents > 5000:
        errors.append("Price cannot be more than $50.")

    if category not in ["Drinks", "Food", "Snacks", "Desserts"]:
        errors.append("Please select a valid category.")

    if len(name) > 50:
        errors.append("Menu item name cannot exceed 50 characters.")

    return errors

# Edit an existing menu item
@app.route("/admin/menu/<int:item_id>/edit", methods=["GET", "POST"])
def edit_item(item_id):
    database = db.get_db()

    item = database.execute(
        "SELECT * FROM menu_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if item is None:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        price = request.form.get("price", type=float)

        price_cents = None
        if price is not None:
            price_cents = round(price * 100)

        errors = validate_item(name, category, price_cents)

        if errors:
            return render_template(
                "edit_item.html",
                item=item,
                errors=errors,
                name=name,
                category=category,
                price=request.form.get("price", "")
            )

        database.execute(
            """
            UPDATE menu_items
            SET name = ?, category = ?, price_cents = ?
            WHERE id = ?
            """,
            (name, category, price_cents, item_id)
        )

        database.commit()

        flash("Menu item updated successfully!")
        return redirect(url_for("menu"))

    return render_template(
        "edit_item.html",
        item=item,
        errors=[],
        name=item["name"],
        category=item["category"],
        price=f"{item['price_cents'] / 100:.2f}"
    )

# Delete a menu item
@app.route("/admin/menu/<int:item_id>/delete", methods=["POST"])
def delete_item(item_id):
    database = db.get_db()

    item = database.execute(
        "SELECT * FROM menu_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if item is None:
        abort(404)

    ordered_item = database.execute(
        "SELECT id FROM order_items WHERE menu_item_id = ? LIMIT 1",
        (item_id,)
    ).fetchone()

    if ordered_item:
        database.execute(
            "UPDATE menu_items SET available = 0 WHERE id = ?",
            (item_id,)
        )
        flash("This item has orders, so it was marked unavailable.")
    else:
        database.execute(
            "DELETE FROM menu_items WHERE id = ?",
            (item_id,)
        )
        flash("Menu item deleted successfully!")

    database.commit()

    return redirect(url_for("menu"))

# Add a new menu item to the SQLite database
@app.route("/admin/menu/new", methods=["GET", "POST"])
def new_menu_item():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        price = request.form.get("price", type=float)

        price_cents = None
        if price is not None:
            price_cents = round(price * 100)

        errors = validate_item(name, category, price_cents)

        if errors:
            return render_template(
                "admin_menu_new.html",
                errors=errors,
                name=name,
                category=category,
                price=request.form.get("price", "")
            )

        database = db.get_db()

        database.execute(
            "INSERT INTO menu_items (name, category, price_cents) VALUES (?, ?, ?)",
            (name, category, price_cents)
        )

        database.commit()

        flash("Menu item added successfully!")
        return redirect(url_for("menu"))

    return render_template(
        "admin_menu_new.html",
        errors=[],
        name="",
        category="",
        price=""
    )
if __name__ == "__main__":
    app.run(debug=True)
