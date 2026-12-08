# 🧊 FridgeSmart

### Smart Cooling. Smarter Choice.

FridgeSmart is a Django-based refrigerator e-commerce web application designed to provide customers with a convenient platform to explore, compare, and purchase refrigerators online.

The system offers product browsing, brand-based filtering, product details, shopping cart management, order processing, and an administration dashboard for managing store operations.

## 🚀 Project Overview

FridgeSmart aims to simplify the refrigerator shopping experience through a user-friendly online platform.

Customers can explore different refrigerator models, compare products, manage their shopping carts, and place orders. Administrators can manage products, inventory, orders, and customer support activities.

## 🛠️ Technologies Used

| Technology | Purpose                  |
| ---------- | ------------------------ |
| Python     | Backend Programming      |
| Django     | Web Framework            |
| SQLite     | Database                 |
| HTML5      | Web Structure            |
| CSS3       | Styling                  |
| JavaScript | Frontend Interactivity   |
| Bootstrap  | Responsive UI Components |

## ✨ Key Features

### Customer Module

- User Registration and Login
- Browse Refrigerator Products
- Brand and Category Filtering
- Product Details
- Product Comparison
- Shopping Cart
- Checkout and Payment Interface
- Order Management
- Customer Account Management

### Admin Module

- Admin Dashboard
- Product Management
- Inventory Management
- Order Management
- Warranty Management
- Customer Support Management

## 📂 Project Structure

```text
MCA MINI PROJECT/
│
├── core/
│   ├── migrations/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   └── admin.py
│
├── data/
├── fridgesmart/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── media/
│   ├── brands/
│   └── products/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── templates/
│   ├── admin/
│   ├── auth/
│   └──
│
├── manage.py
├── requirements.txt
└── README.md
```

## ⚙️ Installation and Setup

### Step 1: Clone the Repository

```bash
git clone https://github.com/26PMC136/FridgeSmart.git
```

### Step 2: Open Project Folder

```bash
cd FridgeSmart
```

### Step 3: Create Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate Virtual Environment

Windows:

```bash
venv\Scripts\activate
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Apply Database Migrations

```bash
python manage.py migrate
```

### Step 7: Run Development Server

```bash
python manage.py runserver
```

Open your browser:

http://127.0.0.1:8000/

## 🎓 Project Information

**Project Name:** FridgeSmart

**Project Type:** MCA First Semester Mini Project

**Domain:** E-Commerce

**Backend:** Python Django

**Database:** SQLite

## 👨‍💻 Developer

**Name:** Libin C.

**GitHub:** https://github.com/26PMC136

## 📌 Future Enhancements

- Online Payment Gateway Integration
- Advanced Product Recommendation System
- Improved Product Comparison
- Enhanced Order Tracking
- Mobile-Friendly User Experience

---

⭐ If you find this project interesting, feel free to explore the repository!
