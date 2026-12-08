"""
FridgeSmart - Core Application URL Routing

Defines URL endpoints for:
- Authentication & Account (/login, /register, /logout, /account)
- Homepage & Brands (/home, /brands)
- Catalog & Details (/refrigerators, /refrigerators/<id>)
- Cart & Checkout (/cart, /checkout, /payment/<order_id>, /order-confirmation/<order_id>)
- Graceful legacy redirects for clean backwards compatibility
"""

from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    # 1. Customer Authentication Flow
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('account/', views.account_view, name='account'),

    # 2. FridgeSmart Home Page
    path('', views.home, name='home'),
    path('home/', views.home, name='home_page'),

    # 3. Brands Showcase
    path('brands/', views.brands_view, name='brands'),
    path('brands/<int:brand_id>/', views.brands_view, name='brand_detail'),
    path('brands/showcase/', views.brands_view, name='brand_showcase_index'),
    path('brands/showcase/<int:brand_id>/', views.brands_view, name='brand_showcase'),

    # 4. Refrigerator Catalog (Max 20 models, Search & Filters)
    path('refrigerators/', views.catalog, name='catalog'),
    path('catalog/', views.catalog, name='catalog_alt'),

    # 5. Product Details & Multi-Image Gallery
    path('refrigerators/<int:pk>/', views.product_detail, name='product_detail'),

    # 6. Shopping Cart Flow
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:product_id>/', views.update_cart, name='update_cart'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),

    # 7. Checkout, Demo Payment & Order Confirmation
    path('checkout/', views.checkout_view, name='checkout'),
    path('payment/<str:order_id>/', views.demo_payment_view, name='demo_payment'),
    path('order-confirmation/<str:order_id>/', views.order_confirmation_view, name='order_confirmation'),

    # Graceful redirects for unwanted/legacy routes to ensure no broken links
    path('compare/', views.catalog, name='compare'),
    path('calculator/', views.catalog, name='calculator'),
    path('space-checker/', views.catalog, name='space_checker'),
    path('smart-finder/', views.catalog, name='smart_finder'),
    path('orders/', views.account_view, name='orders'),
    path('warranty/', views.account_view, name='warranty'),
    path('customer-care/', views.account_view, name='customer_care'),
    path('wishlist/', views.account_view, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),
]
