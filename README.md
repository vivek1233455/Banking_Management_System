# Banking Management System (Python + MySQL)

## Setup
1. Install Python 3.
2. Install MySQL Server and start it.
3. Open MySQL Workbench and run `schema.sql`.
4. Edit `db_connection.py` and replace `YOUR_MYSQL_PASSWORD`.
5. In the project terminal run:
   `python -m pip install -r requirements.txt`
6. Run:
   `python main.py`

## Features
- Customer registration
- Savings/current account creation
- Deposit and withdrawal
- Account-to-account transfer
- Balance inquiry
- Full transaction history
- Latest five transactions (mini statement)

## Important
This is an educational project, not production banking software. Do not use real customer data or real funds. A production system needs authentication, authorization, audit controls, encryption, stronger validation, monitoring, and security review.
