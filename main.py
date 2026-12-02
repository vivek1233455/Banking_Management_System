from decimal import Decimal, InvalidOperation
from secrets import randbelow
from mysql.connector import Error
from db_connection import get_connection


def read_amount(prompt):
    try:
        amount = Decimal(input(prompt).strip())
        if not amount.is_finite() or amount <= 0:
            raise InvalidOperation
        return amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        print("Enter a valid amount greater than zero.")
        return None


def register_customer():
    name = input("Customer name: ").strip()
    phone = input("Phone number: ").strip()
    email = input("Email (optional): ").strip() or None
    address = input("Address (optional): ").strip() or None
    if not name or not phone or not phone.isdigit() or not 10 <= len(phone) <= 15:
        print("Name and a valid 10-15 digit phone number are required.")
        return

    conn = get_connection()
    if not conn:
        return
    try:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO customer (customer_name, phone, email, address)
               VALUES (%s, %s, %s, %s)""",
            (name, phone, email, address)
        )
        conn.commit()
        print("Customer registered. Customer ID:", cur.lastrowid)
    except Error as exc:
        conn.rollback()
        print("Could not register customer:", exc)
    finally:
        cur.close()
        conn.close()


def create_account():
    try:
        customer_id = int(input("Customer ID: "))
    except ValueError:
        print("Customer ID must be a number.")
        return
    account_type = input("Account type (Savings/Current): ").strip().title()
    if account_type not in ("Savings", "Current"):
        print("Choose Savings or Current.")
        return
    initial = read_amount("Initial deposit: ")
    if initial is None:
        return

    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        cur.execute("SELECT customer_id FROM customer WHERE customer_id=%s", (customer_id,))
        if not cur.fetchone():
            print("Customer not found.")
            return
        # Retry in the extremely unlikely event of a generated number collision.
        for _ in range(5):
            account_number = str(10**11 + randbelow(9 * 10**11))
            try:
                cur.execute(
                    """INSERT INTO account
                       (customer_id, account_number, account_type, balance)
                       VALUES (%s, %s, %s, %s)""",
                    (customer_id, account_number, account_type, initial)
                )
                break
            except Error as exc:
                if getattr(exc, "errno", None) != 1062:
                    raise
        else:
            raise RuntimeError("Could not generate a unique account number.")
        account_id = cur.lastrowid
        cur.execute(
            """INSERT INTO transactions (account_id, transaction_type, amount)
               VALUES (%s, 'DEPOSIT', %s)""",
            (account_id, initial)
        )
        conn.commit()
        print("Account created. Account number:", account_number)
    except (Error, RuntimeError) as exc:
        conn.rollback()
        print("Account creation failed:", exc)
    finally:
        cur.close()
        conn.close()


def deposit():
    account_number = input("Account number: ").strip()
    amount = read_amount("Deposit amount: ")
    if amount is None:
        return
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        cur.execute("SELECT account_id FROM account WHERE account_number=%s FOR UPDATE",
                    (account_number,))
        row = cur.fetchone()
        if not row:
            print("Account not found.")
            return
        account_id = row[0]
        cur.execute("UPDATE account SET balance=balance+%s WHERE account_id=%s",
                    (amount, account_id))
        cur.execute("""INSERT INTO transactions
                       (account_id, transaction_type, amount)
                       VALUES (%s, 'DEPOSIT', %s)""", (account_id, amount))
        conn.commit()
        print("Deposit successful.")
    except Error as exc:
        conn.rollback()
        print("Deposit failed:", exc)
    finally:
        cur.close()
        conn.close()


def withdraw():
    account_number = input("Account number: ").strip()
    amount = read_amount("Withdrawal amount: ")
    if amount is None:
        return
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        cur.execute("SELECT account_id, balance FROM account WHERE account_number=%s FOR UPDATE",
                    (account_number,))
        row = cur.fetchone()
        if not row:
            print("Account not found.")
            return
        account_id, balance = row
        if Decimal(str(balance)) < amount:
            print("Insufficient balance.")
            return
        cur.execute("UPDATE account SET balance=balance-%s WHERE account_id=%s",
                    (amount, account_id))
        cur.execute("""INSERT INTO transactions
                       (account_id, transaction_type, amount)
                       VALUES (%s, 'WITHDRAW', %s)""", (account_id, amount))
        conn.commit()
        print("Withdrawal successful.")
    except Error as exc:
        conn.rollback()
        print("Withdrawal failed:", exc)
    finally:
        cur.close()
        conn.close()


def transfer():
    source = input("From account number: ").strip()
    destination = input("To account number: ").strip()
    if source == destination:
        print("Source and destination accounts must be different.")
        return
    amount = read_amount("Transfer amount: ")
    if amount is None:
        return
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        # Lock both rows in a consistent order to reduce deadlock risk.
        numbers = sorted([source, destination])
        cur.execute(
            "SELECT account_number, account_id, balance FROM account "
            "WHERE account_number IN (%s, %s) ORDER BY account_number FOR UPDATE",
            tuple(numbers)
        )
        rows = cur.fetchall()
        by_number = {r[0]: (r[1], Decimal(str(r[2]))) for r in rows}
        if source not in by_number or destination not in by_number:
            print("One or both accounts were not found.")
            return
        source_id, source_balance = by_number[source]
        destination_id, _ = by_number[destination]
        if source_balance < amount:
            print("Insufficient balance.")
            return

        cur.execute("UPDATE account SET balance=balance-%s WHERE account_id=%s",
                    (amount, source_id))
        cur.execute("UPDATE account SET balance=balance+%s WHERE account_id=%s",
                    (amount, destination_id))
        cur.execute("""INSERT INTO transactions
                       (account_id, transaction_type, amount, related_account)
                       VALUES (%s, 'TRANSFER_OUT', %s, %s)""",
                    (source_id, amount, destination))
        cur.execute("""INSERT INTO transactions
                       (account_id, transaction_type, amount, related_account)
                       VALUES (%s, 'TRANSFER_IN', %s, %s)""",
                    (destination_id, amount, source))
        conn.commit()
        print("Transfer successful.")
    except Error as exc:
        conn.rollback()
        print("Transfer failed:", exc)
    finally:
        cur.close()
        conn.close()


def check_balance():
    number = input("Account number: ").strip()
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        cur.execute("""SELECT account_number, account_type, balance
                       FROM account WHERE account_number=%s""", (number,))
        row = cur.fetchone()
        if row:
            print(f"Account: {row[0]} | Type: {row[1]} | Balance: Rs. {row[2]}")
        else:
            print("Account not found.")
    except Error as exc:
        print("Balance inquiry failed:", exc)
    finally:
        cur.close()
        conn.close()


def show_transactions(mini=False):
    number = input("Account number: ").strip()
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    try:
        sql = """SELECT t.transaction_id, t.transaction_type, t.amount,
                        t.related_account, t.transaction_date
                 FROM transactions t
                 JOIN account a ON a.account_id=t.account_id
                 WHERE a.account_number=%s
                 ORDER BY t.transaction_date DESC, t.transaction_id DESC"""
        if mini:
            sql += " LIMIT 5"
        cur.execute(sql, (number,))
        rows = cur.fetchall()
        if not rows:
            print("No transactions found.")
            return
        print("\nID | Type | Amount | Related account | Date")
        for row in rows:
            print(" | ".join(str(value) if value is not None else "-" for value in row))
    except Error as exc:
        print("Could not retrieve transactions:", exc)
    finally:
        cur.close()
        conn.close()


def main():
    while True:
        print("""
========== BANKING MANAGEMENT SYSTEM ==========
1. Customer registration
2. Create bank account
3. Deposit money
4. Withdraw money
5. Fund transfer
6. Check account balance
7. Transaction history
8. Mini statement (latest 5)
0. Exit
""")
        choice = input("Enter choice: ").strip()
        actions = {
            "1": register_customer,
            "2": create_account,
            "3": deposit,
            "4": withdraw,
            "5": transfer,
            "6": check_balance,
            "7": lambda: show_transactions(False),
            "8": lambda: show_transactions(True),
        }
        if choice == "0":
            print("Thank you for using the Banking Management System.")
            break
        action = actions.get(choice)
        if action:
            action()
        else:
            print("Invalid choice. Try again.")


if __name__ == "__main__":
    main()
