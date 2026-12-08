"""
URL configuration for fridgesmart project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static
from core import admin_views

urlpatterns = [
    # Stitch Admin Dashboard Operations Portal routes
    path('admin/', admin_views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/products/', admin_views.admin_products_view, name='admin_products'),
    path('admin/orders/', admin_views.admin_orders_view, name='admin_orders'),
    path('admin/warranty/', admin_views.admin_warranty_view, name='admin_warranty'),
    path('admin/tickets/', admin_views.admin_tickets_view, name='admin_tickets'),
    path('admin/update-product-stock/', admin_views.admin_update_product_stock, name='admin_update_product_stock'),
    path('admin/create-product/', admin_views.admin_create_product, name='admin_create_product'),
    path('admin/edit-product/', admin_views.admin_edit_product, name='admin_edit_product'),
    path('admin/set-product-status/', admin_views.admin_set_product_status, name='admin_set_product_status'),
    path('admin/delete-product-image/', admin_views.admin_delete_product_image, name='admin_delete_product_image'),
    path('admin/delete-order/', admin_views.admin_delete_order, name='admin_delete_order'),
    path('admin/delete-ticket/', admin_views.admin_delete_ticket, name='admin_delete_ticket'),
    path('admin/create-brand/', admin_views.admin_create_brand, name='admin_create_brand'),
    path('admin/create-category/', admin_views.admin_create_category, name='admin_create_category'),
    path('admin/update-order-status/', admin_views.admin_update_order_status, name='admin_update_order_status'),
    path('admin/update-ticket/', admin_views.admin_update_ticket, name='admin_update_ticket'),

    # Stitch UI Custom Admin Views for Stock History & Classic ModelAdmin Directory
    path('admin/core/stockhistory/', admin_views.admin_stock_history_view, name='admin_stock_history'),
    path('admin/stock-history/', admin_views.admin_stock_history_view, name='admin_stock_history_alt'),
    path('admin/stock-history/log/', admin_views.admin_log_stock_movement, name='admin_log_stock_movement'),
    path('admin/core/', admin_views.admin_classic_models_view, name='admin_classic_models'),
    path('admin/models/', admin_views.admin_classic_models_view, name='admin_classic_models_alt'),

    # Direct changelist routing to custom Stitch operational desks
    path('admin/core/product/', lambda request: redirect('admin_products'), name='admin_core_product_redirect'),
    path('admin/core/order/', lambda request: redirect('admin_orders'), name='admin_core_order_redirect'),
    path('admin/core/supportticket/', lambda request: redirect('admin_tickets'), name='admin_core_supportticket_redirect'),
    path('admin/core/warrantyrecord/', lambda request: redirect('admin_warranty'), name='admin_core_warrantyrecord_redirect'),
    path('admin/core/warrantyservicerequest/', lambda request: redirect('admin_warranty'), name='admin_core_warrantyservice_redirect'),

    # Standard Django ModelAdmin routes & auth fallthrough
    path('admin/', admin.site.urls),

    # Storefront consumer routes
    path('', include('core.urls', namespace='core'))
]

# Serve media files during local development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
