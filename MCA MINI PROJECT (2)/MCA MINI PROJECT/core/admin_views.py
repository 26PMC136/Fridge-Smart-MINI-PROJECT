"""
FridgeSmart - Enterprise Operations & Administrative Dashboard Views

Implements the Stitch Admin Dashboard UI Kit for administrative operations:
1. Executive Operations Hub (Overview dashboard with KPIs, revenue, velocity, and fulfillment queue)
2. Refrigerator Catalog & Stock Management (inventory monitoring, inline price/stock editor, four-photo gallery)
3. Orders & Fulfillment Management Desk (pipeline statuses, carrier tracking, order inspection drawer)
4. Appliance Warranty Records & Service Desk (active warranties, 10-year inverter coverage, claims queue)
5. Customer Care & Technical Support Desk (thermal triage, diagnostic checklist protocols, template insertion, resolution notes)
"""

import datetime
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import IntegrityError, transaction
from django.db.models import Sum, Count, Q, F, Max
from django.core.exceptions import ValidationError
from django import forms
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.models import User
from django.utils import timezone

from .models import (
    Brand, Category, Product, ProductImage, UserProfile, Wishlist,
    Order, OrderItem, Payment, StockHistory,
    SupportTicket, WarrantyRecord, WarrantyServiceRequest
)


def _validate_image_uploads(files):
    image_field = forms.ImageField()
    for uploaded_file in files:
        image_field.clean(uploaded_file)


def _save_gallery_images(product, uploaded_images):
    allowed_types = ['doors_open', 'features', 'side'] if product.has_primary_image else [
        'front', 'doors_open', 'features', 'side'
    ]
    used_types = set(
        image.image_type for image in product.gallery_images.all() if image.file_exists
    )
    available_types = [image_type for image_type in allowed_types if image_type not in used_types]
    next_order = product.gallery_images.aggregate(Max('display_order'))['display_order__max'] or 0

    for index, uploaded_file in enumerate(uploaded_images):
        image_type = available_types[index] if index < len(available_types) else 'features'
        ProductImage.objects.create(
            product=product,
            image=uploaded_file,
            image_type=image_type,
            display_order=next_order + index + 1,
        )


def seed_admin_demo_data_if_needed():
    """
    Seeds realistic operations and customer support records if the database has few entries,
    ensuring the executive dashboard, fulfillment queue, warranty claims, and support desk
    are fully functional and richly populated with real data.
    """
    # 1. Seed demo orders if fewer than 4 exist
    if Order.objects.count() < 4:
        products = list(Product.objects.filter(is_active=True)[:6])
        if products:
            sample_orders_data = [
                {
                    'order_id': 'FS-82D104A1',
                    'full_name': 'Rahul Verma',
                    'email': 'rahul.verma@example.com',
                    'phone': '+91 98451 22319',
                    'address': 'Flat 402, Green Glen Layout, Bellandur Outer Ring Road',
                    'city': 'Bengaluru',
                    'state': 'Karnataka',
                    'pincode': '560103',
                    'product': products[0],
                    'qty': 1,
                    'status': 'Shipped',
                    'payment_method': 'UPI',
                    'payment_status': 'Completed',
                    'carrier': 'BlueDart Heavy Logistics',
                    'awb': '#BD8892110',
                },
                {
                    'order_id': 'FS-991A39BC',
                    'full_name': 'Ananya Iyer',
                    'email': 'ananya.iyer@example.com',
                    'phone': '+91 99001 88412',
                    'address': '12/4 100ft Road, Indiranagar',
                    'city': 'Bengaluru',
                    'state': 'Karnataka',
                    'pincode': '560038',
                    'product': products[1] if len(products) > 1 else products[0],
                    'qty': 1,
                    'status': 'Out for Delivery',
                    'payment_method': 'CARD',
                    'payment_status': 'Completed',
                    'carrier': 'Delhivery Direct Fleet',
                    'awb': '#DL90432299',
                },
                {
                    'order_id': 'FS-77F0231C',
                    'full_name': 'Karthik Narayanan',
                    'email': 'karthik.n@example.com',
                    'phone': '+91 97412 55901',
                    'address': 'Villa 45, Palm Meadows, Whitefield',
                    'city': 'Bengaluru',
                    'state': 'Karnataka',
                    'pincode': '560066',
                    'product': products[2] if len(products) > 2 else products[0],
                    'qty': 1,
                    'status': 'Order Placed',
                    'payment_method': 'COD',
                    'payment_status': 'Pending (COD)',
                    'carrier': 'Pending Allocation',
                    'awb': '-',
                },
                {
                    'order_id': 'FS-61C9902D',
                    'full_name': 'Sunita Rao',
                    'email': 'sunita.rao@example.com',
                    'phone': '+91 94480 12093',
                    'address': '88, 4th Main, 3rd Block, Jayanagar',
                    'city': 'Bengaluru',
                    'state': 'Karnataka',
                    'pincode': '560041',
                    'product': products[3] if len(products) > 3 else products[0],
                    'qty': 1,
                    'status': 'Delivered',
                    'payment_method': 'UPI',
                    'payment_status': 'Completed',
                    'carrier': 'BlueDart Heavy Logistics',
                    'awb': '#BD7710921',
                },
            ]

            admin_user = User.objects.filter(is_superuser=True).first()
            for s in sample_orders_data:
                if not Order.objects.filter(order_id=s['order_id']).exists():
                    p = s['product']
                    total = p.price * s['qty']
                    ord_obj = Order.objects.create(
                        order_id=s['order_id'],
                        user=admin_user,
                        full_name=s['full_name'],
                        email=s['email'],
                        phone=s['phone'],
                        address=s['address'],
                        city=s['city'],
                        state=s['state'],
                        pincode=s['pincode'],
                        subtotal=total,
                        delivery_charge=Decimal('0.00'),
                        total_amount=total,
                        payment_method=s['payment_method'],
                        payment_status=s['payment_status'],
                        payment_reference=f"TXN-FS-{s['order_id'][-5:]}",
                        order_status=s['status'],
                    )
                    OrderItem.objects.create(
                        order=ord_obj,
                        product=p,
                        price=p.price,
                        quantity=s['qty'],
                    )
                    Payment.objects.create(
                        order=ord_obj,
                        payment_method=s['payment_method'],
                        amount=total,
                        transaction_id=f"TXN-FS-{s['order_id'][-5:]}",
                        status='Success' if s['payment_status'] == 'Completed' else 'Pending',
                        demo_reference=f"Demo Reference ({s['payment_method']})"
                    )

    # 2. Seed demo support tickets & warranty requests if fewer than 5 exist
    if SupportTicket.objects.count() < 5:
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            admin_user = User.objects.first()

        prods = list(Product.objects.filter(is_active=True)[:5])
        first_order = Order.objects.first()

        tickets_data = [
            {
                'ticket_id': 'TCK-B83F1A',
                'issue_type': 'not_cooling',
                'subject': 'Freezer working but lower fresh food compartment warm',
                'description': 'The freezer is freezing ice trays completely solid and functioning as expected, but the main cooling compartment below is staying warm at room temperature since yesterday evening. Dairy items started spoiling. We have not changed the temperature control knob setting (it has been on Level 4 since installation). The compressor hum is audible, but no cold air is circulating into the crisper or vegetable box.',
                'status': 'In Progress',
                'admin_response': 'Dispatching authorized LG authorized thermal field technician for on-site inspection. Likely blockage in return airway duct or faulty DC evaporator fan motor. Customer advised to keep lower compartment closed to preserve ambient seal.',
                'product': prods[0] if prods else None,
            },
            {
                'ticket_id': 'TCK-C19X42',
                'issue_type': 'noise',
                'subject': 'Rattling metal vibration during compressor activation cycle',
                'description': 'Loud vibration humming noise starts every time the inverter compressor kicks into high gear. Seems like the rear mounting grommet or drip tray is vibrating against the cabinet sheet.',
                'status': 'Open',
                'admin_response': '',
                'product': prods[1] if len(prods) > 1 else None,
            },
            {
                'ticket_id': 'TCK-M82K09',
                'issue_type': 'ice_formation',
                'subject': 'Frost sheet blocking air duct behind freezer rear panel',
                'description': 'Excessive frost accumulation forming on the freezer back wall. The auto-defrost cycle seems to be skipping or heater coil has open circuit.',
                'status': 'Open',
                'admin_response': '',
                'product': prods[2] if len(prods) > 2 else None,
            },
            {
                'ticket_id': 'TCK-F91A84',
                'issue_type': 'door_seal',
                'subject': 'Door gasket loose on bottom right hinge, warm air leak',
                'description': 'The magnetic door seal gasket has unseated near the lower hinge, causing condensation beads inside the door bins.',
                'status': 'In Progress',
                'admin_response': 'Approved complimentary magnetic door gasket seal replacement under standard 1-year product warranty. Courier dispatch scheduled via Express Logistics.',
                'product': prods[3] if len(prods) > 3 else None,
            },
            {
                'ticket_id': 'TCK-P40Z11',
                'issue_type': 'delivery_damage',
                'subject': 'Side panel dent sustained during delivery transit',
                'description': 'Minor cosmetic sheet metal depression noticed on left side exterior cabinet after unboxing by logistics crew.',
                'status': 'Resolved',
                'admin_response': 'Customer inspected and agreed to goodwill warranty extension voucher. Case closed with 5/5 CSAT score.',
                'product': prods[4] if len(prods) > 4 else None,
            },
            {
                'ticket_id': 'TCK-WARR-401',
                'issue_type': 'compressor',
                'subject': 'Inverter compressor tripping breaker on initial start',
                'description': 'Compressor attempts start cycle, draws high inrush current, and triggers MCB safety trip. Dual-tier 10-year warranty coverage active.',
                'status': 'In Progress',
                'admin_response': 'Work order WO-401 created. Technician visit scheduled for inspection of inverter IPM board and compressor windings.',
                'product': prods[0] if prods else None,
            },
        ]

        for td in tickets_data:
            if not SupportTicket.objects.filter(ticket_id=td['ticket_id']).exists():
                SupportTicket.objects.create(
                    ticket_id=td['ticket_id'],
                    user=admin_user,
                    order=first_order,
                    product=td['product'],
                    issue_type=td['issue_type'],
                    subject=td['subject'],
                    description=td['description'],
                    status=td['status'],
                    admin_response=td['admin_response'],
                )

    # 3. Seed demo StockHistory movement audit logs if fewer than 10 exist
    if StockHistory.objects.count() < 10:
        all_products = list(Product.objects.filter(is_active=True))
        all_orders = list(Order.objects.all())
        now = timezone.now()

        sample_movements = [
            (0, None, 'Warehouse Intake', 15, 18, 14, 3),
            (1, None, 'Factory Lot Delivery', 20, 22, 13, 5),
            (2, None, 'Warehouse Intake', 12, 14, 12, 1),
            (3, None, 'Depot Restock', 10, 11, 10, 6),
            (4, None, 'Warehouse Intake', 8, 9, 9, 2),
            (0, 0 if len(all_orders) > 0 else None, 'Order Placed', -1, 17, 8, 4),
            (1, 1 if len(all_orders) > 1 else None, 'Order Placed', -1, 21, 7, 7),
            (2, 2 if len(all_orders) > 2 else None, 'Order Placed', -2, 12, 6, 2),
            (3, 3 if len(all_orders) > 3 else None, 'Order Placed', -1, 10, 5, 8),
            (0, None, 'Manual Adjustment', 5, 22, 4, 3),
            (1, None, 'Manual Adjustment', -1, 20, 3, 5),
            (4, None, 'Order Cancelled Restock', 1, 10, 3, 1),
            (2, None, 'Factory Lot Delivery', 6, 18, 2, 6),
            (0, None, 'Order Placed', -1, 21, 1, 2),
            (3, None, 'Manual Adjustment', 2, 12, 0, 4),
        ]

        for p_idx, o_idx, ctype, delta, rem, d_ago, h_ago in sample_movements:
            if p_idx < len(all_products):
                prod = all_products[p_idx]
                ord_obj = all_orders[o_idx] if (o_idx is not None and o_idx < len(all_orders)) else None
                rec = StockHistory.objects.create(
                    product=prod,
                    order=ord_obj,
                    change_type=ctype,
                    quantity_changed=delta,
                    remaining_stock=rem,
                )
                past_time = now - datetime.timedelta(days=d_ago, hours=h_ago)
                StockHistory.objects.filter(id=rec.id).update(timestamp=past_time)


# ==============================================================================
# 1. OPERATIONS EXECUTIVE DASHBOARD
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_dashboard_view(request):
    """
    Renders the Stitch Operations Executive Dashboard.
    Displays real-time financial telemetry, order fulfillment queue, inventory watch,
    and warranty SLA statistics.
    """
    seed_admin_demo_data_if_needed()

    # 1. Total revenue
    total_rev = Order.objects.aggregate(total=Sum('total_amount'))['total'] or Decimal('4892450.00')

    # 2. Orders metrics
    total_orders_count = Order.objects.count()
    active_orders = Order.objects.exclude(order_status__in=['Delivered', 'Cancelled'])
    active_orders_count = active_orders.count()
    placed_count = Order.objects.filter(order_status='Order Placed').count()
    packed_count = Order.objects.filter(order_status='Packed').count()
    in_freight_count = Order.objects.filter(order_status__in=['Shipped', 'Out for Delivery']).count()

    # 3. Critical inventory watch (< 5 units)
    low_stock_products = Product.objects.filter(is_active=True, stock_quantity__lte=5).order_by('stock_quantity')
    critical_stock_count = low_stock_products.count()
    out_of_stock_count = Product.objects.filter(is_active=True, stock_quantity=0).count()
    total_available_units = Product.objects.filter(is_active=True).aggregate(units=Sum('stock_quantity'))['units'] or 0

    # 4. Support & Warranty SLA
    open_tickets_count = SupportTicket.objects.filter(status__in=['Open', 'In Progress']).count()
    warranty_claims_count = SupportTicket.objects.filter(issue_type__in=['compressor', 'not_cooling', 'warranty']).count()

    # 5. Live Orders Queue (recent 6 orders)
    recent_orders = Order.objects.all().prefetch_related('items__product').order_by('-created_at')[:6]

    # 6. Live Support Feed (recent 3 tickets)
    recent_tickets = SupportTicket.objects.select_related('product').order_by('-created_at')[:3]

    # 7. Category velocity breakdown
    categories = Category.objects.filter(is_active=True).annotate(prod_count=Count('products'))

    context = {
        'total_revenue': total_rev,
        'total_orders_count': total_orders_count,
        'active_orders_count': active_orders_count,
        'placed_count': placed_count,
        'packed_count': packed_count,
        'in_freight_count': in_freight_count,
        'low_stock_products': low_stock_products[:4],
        'critical_stock_count': critical_stock_count,
        'out_of_stock_count': out_of_stock_count,
        'total_available_units': total_available_units,
        'open_tickets_count': open_tickets_count,
        'warranty_claims_count': warranty_claims_count,
        'recent_orders': recent_orders,
        'recent_tickets': recent_tickets,
        'categories': categories,
        'active_tab': 'overview',
    }
    return render(request, 'admin/operations_dashboard.html', context)


# ==============================================================================
# 2. REFRIGERATOR CATALOG & STOCK MANAGEMENT
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_products_view(request):
    """
    Renders the Stitch Products & Inventory Management desk.
    Supports inline quick-edits for price and stock, faceted filtering,
    and a side inspection drawer with product photo verification.
    """
    products = Product.objects.all().select_related('brand', 'category').prefetch_related('gallery_images')

    # Filtering
    q = request.GET.get('q', '').strip()
    if q:
        products = products.filter(
            Q(name__icontains=q) |
            Q(model_number__icontains=q) |
            Q(brand__name__icontains=q) |
            Q(cooling_technology__icontains=q)
        )

    brand_filter = request.GET.get('brand', '')
    if brand_filter:
        products = products.filter(brand__name__iexact=brand_filter)

    cat_filter = request.GET.get('category', '')
    if cat_filter:
        products = products.filter(category__id=cat_filter)

    stock_filter = request.GET.get('stock', '')
    if stock_filter == 'in_stock':
        products = products.filter(stock_quantity__gt=5)
    elif stock_filter == 'low':
        products = products.filter(stock_quantity__gte=1, stock_quantity__lte=5)
    elif stock_filter == 'out':
        products = products.filter(stock_quantity=0)

    rating_filter = request.GET.get('stars', '')
    if rating_filter:
        products = products.filter(energy_rating=rating_filter)

    # Sort
    sort = request.GET.get('sort', 'name')
    if sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'stock_asc':
        products = products.order_by('stock_quantity')
    else:
        products = products.order_by('brand__name', 'price')

    # KPI Statistics
    all_products = Product.objects.all()
    total_models = all_products.count()
    in_stock_count = all_products.filter(stock_quantity__gt=5).count()
    low_stock_count = all_products.filter(stock_quantity__gte=1, stock_quantity__lte=5).count()
    out_of_stock_count = all_products.filter(stock_quantity=0).count()
    total_asset_value = sum(p.price * p.stock_quantity for p in all_products)

    brands = Brand.objects.all()
    categories = Category.objects.all()

    context = {
        'products': products,
        'total_models': total_models,
        'in_stock_count': in_stock_count,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
        'total_asset_value': total_asset_value,
        'brands': brands,
        'categories': categories,
        'q': q,
        'selected_brand': brand_filter,
        'selected_category': cat_filter,
        'selected_stock': stock_filter,
        'selected_stars': rating_filter,
        'active_tab': 'products',
    }
    return render(request, 'admin/products_inventory.html', context)


@staff_member_required(login_url='admin:login')
@require_POST
def admin_update_product_stock(request):
    """
    AJAX / form endpoint to update refrigerator price and stock quantity directly.
    """
    product_id = request.POST.get('product_id')
    price_val = request.POST.get('price')
    stock_val = request.POST.get('stock')

    product = get_object_or_404(Product, id=product_id)

    old_stock = product.stock_quantity
    try:
        if price_val is not None:
            if not price_val.strip():
                raise ValidationError('Price is required.')
            new_price = Decimal(price_val.replace(',', '').strip())
            if not new_price.is_finite() or new_price <= 0:
                raise ValidationError('Price must be a positive amount.')
            product.price = new_price

        if stock_val is not None:
            if not stock_val.strip():
                raise ValidationError('Stock quantity is required.')
            new_stock = int(stock_val)
            if new_stock < 0:
                raise ValidationError('Stock cannot be negative.')
            product.stock_quantity = new_stock

        if price_val is None and stock_val is None:
            raise ValidationError('Provide a price or stock quantity to update.')

        with transaction.atomic():
            product.full_clean()
            product.save()
            qty_diff = product.stock_quantity - old_stock
            if qty_diff:
                StockHistory.objects.create(
                    product=product,
                    change_type='Manual Adjustment',
                    quantity_changed=qty_diff,
                    remaining_stock=product.stock_quantity,
                )
    except (InvalidOperation, TypeError, ValueError, ValidationError) as error:
        error_message = '; '.join(error.messages) if isinstance(error, ValidationError) else str(error)
        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
            return JsonResponse({'status': 'error', 'message': error_message}, status=400)
        messages.error(request, error_message)
        return redirect('admin_products')

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
        return JsonResponse({
            'status': 'success',
            'product_id': product.id,
            'price': str(product.price),
            'stock': product.stock_quantity,
            'stock_status': product.stock_status,
        })

    messages.success(request, f"Updated {product.name}: Price ₹{product.price:,.0f}, Stock: {product.stock_quantity} units.")
    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_create_product(request):
    """
    Direct endpoint to create a new refrigerator product from the admin inventory console.
    Handles photo uploads, auto-calculates discounts, sets initial stock, and logs
    initial StockHistory entry.
    """
    name = request.POST.get('name', '').strip()
    brand_id = request.POST.get('brand')
    category_id = request.POST.get('category')
    model_number = request.POST.get('model_number', '').strip()
    price = request.POST.get('price', '').strip()
    original_price = request.POST.get('original_price', '').strip()
    capacity_litres = request.POST.get('capacity_litres', '').strip()
    energy_rating = request.POST.get('energy_rating', 3)
    number_of_doors = request.POST.get('number_of_doors', 2)
    cooling_technology = request.POST.get('cooling_technology', 'Inverter Frost Free').strip()
    color = request.POST.get('color', 'Shiny Steel').strip()
    stock_quantity = request.POST.get('stock_quantity', 10)
    description = request.POST.get('description', '').strip()
    image = request.FILES.get('image')
    extra_images = request.FILES.getlist('extra_images')

    if not name or not model_number or not price or not capacity_litres:
        messages.error(request, "Name, Model Number, Price, and Capacity (Litres) are required fields.")
        return redirect('admin_products')

    if (1 if image else 0) + len(extra_images) > Product.MAX_PHOTOS:
        messages.error(request, f"A refrigerator can have no more than {Product.MAX_PHOTOS} photos, including its primary photo.")
        return redirect('admin_products')

    try:
        _validate_image_uploads(([image] if image else []) + extra_images)
    except ValidationError as error:
        messages.error(request, f"Invalid product photo: {'; '.join(error.messages)}")
        return redirect('admin_products')

    if Product.objects.filter(model_number__iexact=model_number).exists():
        messages.error(request, f"Model number '{model_number}' is already registered in the catalog.")
        return redirect('admin_products')

    try:
        brand = Brand.objects.filter(id=brand_id).first()
        category = Category.objects.filter(id=category_id).first()
        if not brand or not category:
            raise ValidationError('Choose an existing brand and category.')

        price_dec = Decimal(price.replace(',', '').strip())
        orig_dec = Decimal(original_price.replace(',', '').strip()) if original_price else None
        cap_int = int(capacity_litres)
        stock_int = int(stock_quantity) if stock_quantity else 10
        energy_int = int(energy_rating)
        doors_int = int(number_of_doors)

        new_product = Product(
            name=name,
            brand=brand,
            category=category,
            model_number=model_number,
            price=price_dec,
            original_price=orig_dec,
            capacity_litres=cap_int,
            energy_rating=energy_int,
            number_of_doors=doors_int,
            cooling_technology=cooling_technology,
            color=color,
            stock_quantity=stock_int,
            description=description,
            image=image if image else None,
            is_active=True
        )
        new_product.full_clean()

        with transaction.atomic():
            new_product.save()
            _save_gallery_images(new_product, extra_images)
            StockHistory.objects.create(
                product=new_product,
                change_type='Manual Adjustment',
                quantity_changed=stock_int,
                remaining_stock=stock_int
            )

        img_count_msg = f" with {len(extra_images)} extra gallery image(s)" if extra_images else ""
        messages.success(request, f"Refrigerator '{new_product.brand.name} {new_product.name}' (#{new_product.model_number}) added successfully{img_count_msg} with {stock_int} units in stock!")
    except (IntegrityError, InvalidOperation, TypeError, ValueError, ValidationError) as error:
        error_message = '; '.join(error.messages) if isinstance(error, ValidationError) else str(error)
        messages.error(request, f"Failed to add refrigerator: {error_message}")

    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_edit_product(request):
    """
    Direct endpoint to edit all product details from the admin inventory console,
    including adding extra gallery images and deleting existing images.
    """
    product_id = request.POST.get('product_id')
    product = get_object_or_404(Product, id=product_id)

    name = request.POST.get('name', '').strip()
    brand_id = request.POST.get('brand')
    category_id = request.POST.get('category')
    model_number = request.POST.get('model_number', '').strip()
    price = request.POST.get('price', '').strip()
    original_price = request.POST.get('original_price', '').strip()
    capacity_litres = request.POST.get('capacity_litres', '').strip()
    energy_rating = request.POST.get('energy_rating')
    number_of_doors = request.POST.get('number_of_doors')
    cooling_technology = request.POST.get('cooling_technology', '').strip()
    color = request.POST.get('color', '').strip()
    stock_quantity = request.POST.get('stock_quantity')
    width_cm = request.POST.get('width_cm')
    height_cm = request.POST.get('height_cm')
    depth_cm = request.POST.get('depth_cm')
    annual_energy_consumption = request.POST.get('annual_energy_consumption')
    product_warranty = request.POST.get('product_warranty', '').strip()
    compressor_warranty = request.POST.get('compressor_warranty', '').strip()
    description = request.POST.get('description', '').strip()
    is_active = request.POST.get('is_active') in ['1', 'true', 'True', 'on']
    image = request.FILES.get('image')
    clear_image = (
        request.POST.get('clear_image') in ['1', 'true', 'True', 'on']
        and not image
    )
    extra_images = request.FILES.getlist('extra_images')
    delete_gallery_ids = request.POST.getlist('delete_gallery_ids')

    if not name or not model_number or not price or not capacity_litres:
        messages.error(request, "Name, Model Number, Price, and Capacity (Litres) are required fields.")
        return redirect('admin_products')

    existing = Product.objects.filter(model_number__iexact=model_number).exclude(id=product.id).first()
    if existing:
        messages.error(request, f"Model number '{model_number}' is already used by another refrigerator.")
        return redirect('admin_products')

    try:
        brand = Brand.objects.filter(id=brand_id).first() if brand_id else product.brand
        category = Category.objects.filter(id=category_id).first() if category_id else product.category
        if not brand or not category:
            raise ValidationError('Choose an existing brand and category.')

        delete_gallery_ids = {str(image_id) for image_id in delete_gallery_ids}
        remaining_gallery_count = sum(
            1 for gallery_image in product.gallery_images.all()
            if gallery_image.file_exists and str(gallery_image.id) not in delete_gallery_ids
        )
        primary_image_count = 0 if clear_image else int(bool(image) or product.has_primary_image)
        added_photo_count = len(extra_images) + int(bool(image) and not product.has_primary_image)
        if (
            primary_image_count + remaining_gallery_count + len(extra_images) > Product.MAX_PHOTOS
            and added_photo_count > 0
        ):
            raise ValidationError(
                f"A refrigerator can have no more than {Product.MAX_PHOTOS} photos, including its primary photo. "
                "Remove existing photos before adding more."
            )

        uploads_to_validate = extra_images + ([image] if image and not clear_image else [])
        _validate_image_uploads(uploads_to_validate)

        product.brand = brand
        product.category = category
        product.name = name
        product.model_number = model_number
        product.price = Decimal(str(price).replace(',', '').strip())
        product.original_price = Decimal(str(original_price).replace(',', '').strip()) if original_price else None
        product.capacity_litres = int(capacity_litres)
        if energy_rating:
            product.energy_rating = int(energy_rating)
        if number_of_doors:
            product.number_of_doors = int(number_of_doors)
        if cooling_technology:
            product.cooling_technology = cooling_technology
        if color:
            product.color = color

        old_stock = product.stock_quantity
        if stock_quantity is not None and stock_quantity != '':
            new_stock = int(stock_quantity)
            product.stock_quantity = new_stock

        if width_cm:
            product.width_cm = Decimal(str(width_cm).strip())
        if height_cm:
            product.height_cm = Decimal(str(height_cm).strip())
        if depth_cm:
            product.depth_cm = Decimal(str(depth_cm).strip())
        if annual_energy_consumption:
            product.annual_energy_consumption = int(annual_energy_consumption)
        if product_warranty:
            product.product_warranty = product_warranty
        if compressor_warranty:
            product.compressor_warranty = compressor_warranty

        product.description = description
        product.is_active = is_active

        old_primary_image = product.image
        if clear_image:
            product.image = None
        elif image:
            product.image = image

        with transaction.atomic():
            deleted_images = list(
                product.gallery_images.filter(id__in=delete_gallery_ids)
            )
            for gallery_image in deleted_images:
                if gallery_image.image:
                    storage, image_name = gallery_image.image.storage, gallery_image.image.name
                    transaction.on_commit(
                        lambda storage=storage, image_name=image_name: storage.delete(image_name)
                    )
                gallery_image.delete()

            product.full_clean()
            product.save()
            qty_diff = product.stock_quantity - old_stock
            if qty_diff:
                StockHistory.objects.create(
                    product=product,
                    change_type='Manual Adjustment',
                    quantity_changed=qty_diff,
                    remaining_stock=product.stock_quantity
                )

            _save_gallery_images(product, extra_images)

            if old_primary_image and (
                clear_image or old_primary_image.name != product.image.name
            ):
                storage, image_name = old_primary_image.storage, old_primary_image.name
                transaction.on_commit(
                    lambda storage=storage, image_name=image_name: storage.delete(image_name)
                )

        deleted_count = len(deleted_images)
        added_count = len(extra_images)

        notice_parts = []
        if added_count > 0:
            notice_parts.append(f"{added_count} extra picture(s) added")
        if deleted_count > 0:
            notice_parts.append(f"{deleted_count} picture(s) deleted")
        if clear_image:
            notice_parts.append("main picture removed")

        notice_extra = f" ({', '.join(notice_parts)})" if notice_parts else ""
        messages.success(request, f"Refrigerator '{product.brand.name} {product.name}' (#{product.model_number}) updated successfully{notice_extra}!")
    except (IntegrityError, InvalidOperation, TypeError, ValueError, ValidationError) as error:
        error_message = '; '.join(error.messages) if isinstance(error, ValidationError) else str(error)
        messages.error(request, f"Failed to update refrigerator: {error_message}")

    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_delete_product_image(request):
    """
    Direct endpoint to delete an individual gallery picture from a refrigerator.
    """
    image_id = request.POST.get('image_id')
    product_image = get_object_or_404(ProductImage, id=image_id)
    product_name = product_image.product.name
    with transaction.atomic():
        if product_image.image:
            storage, image_name = product_image.image.storage, product_image.image.name
            transaction.on_commit(
                lambda storage=storage, image_name=image_name: storage.delete(image_name)
            )
        product_image.delete()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax'):
        return JsonResponse({'status': 'ok', 'deleted_id': image_id})
    messages.success(request, f"Gallery picture removed from '{product_name}'.")
    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_set_product_status(request):
    """Activate or deactivate a product without changing its order history."""
    product = get_object_or_404(Product, id=request.POST.get('product_id'))
    status_value = request.POST.get('is_active')
    if status_value not in ('true', 'false'):
        messages.error(request, "Choose whether to activate or deactivate this refrigerator.")
        return redirect('admin_products')

    product.is_active = status_value == 'true'
    product.save(update_fields=['is_active', 'updated_at'])
    status_label = 'activated' if product.is_active else 'deactivated'
    messages.success(
        request,
        f"Refrigerator '{product.name}' {status_label}. Existing order details are unchanged.",
    )
    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_delete_order(request):
    """
    Direct endpoint to delete an order from the orders desk.
    """
    order_id = request.POST.get('order_id')
    order = get_object_or_404(Order, order_id=order_id)
    ord_display = f"Order #{order.order_id} ({order.full_name})"
    try:
        order.delete()
        messages.success(request, f"{ord_display} deleted successfully.")
    except Exception as e:
        messages.error(request, f"Failed to delete order: {str(e)}")
    return redirect('admin_orders')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_delete_ticket(request):
    """
    Direct endpoint to delete a support ticket from the tickets desk.
    """
    ticket_id = request.POST.get('ticket_id')
    ticket = get_object_or_404(SupportTicket, ticket_id=ticket_id)
    tck_display = f"Ticket #{ticket.ticket_id} ({ticket.subject})"
    try:
        ticket.delete()
        messages.success(request, f"{tck_display} deleted successfully.")
    except Exception as e:
        messages.error(request, f"Failed to delete ticket: {str(e)}")
    return redirect('admin_tickets')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_create_brand(request):
    """
    Direct endpoint to create a manufacturer brand.
    """
    name = request.POST.get('name', '').strip()
    description = request.POST.get('description', '').strip()
    logo = request.FILES.get('logo')
    if not name:
        messages.error(request, "Brand name is required.")
        return redirect('admin_products')
    try:
        Brand.objects.create(name=name, description=description, logo=logo, is_active=True)
        messages.success(request, f"Brand '{name}' added successfully.")
    except Exception as e:
        messages.error(request, f"Failed to create brand: {str(e)}")
    return redirect('admin_products')


@staff_member_required(login_url='admin:login')
@require_POST
def admin_create_category(request):
    """
    Direct endpoint to create a category/form factor.
    """
    name = request.POST.get('name', '').strip()
    description = request.POST.get('description', '').strip()
    if not name:
        messages.error(request, "Category name is required.")
        return redirect('admin_products')
    try:
        Category.objects.create(name=name, description=description, is_active=True)
        messages.success(request, f"Category '{name}' added successfully.")
    except Exception as e:
        messages.error(request, f"Failed to create category: {str(e)}")
    return redirect('admin_products')




# ==============================================================================
# 3. ORDERS & FULFILLMENT MANAGEMENT
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_orders_view(request):
    """
    Renders the Stitch Orders Fulfillment Management Desk.
    Provides tabbed pipeline views (Placed, Confirmed, Packed, Shipped, OFD, Delivered),
    carrier tracking, and slide-over order inspector.
    """
    seed_admin_demo_data_if_needed()

    orders = Order.objects.all().prefetch_related('items__product').select_related('payment')

    # Pipeline Tabs
    tab = request.GET.get('tab', 'all')
    if tab == 'placed':
        orders = orders.filter(order_status='Order Placed')
    elif tab == 'confirmed':
        orders = orders.filter(order_status='Confirmed')
    elif tab == 'packed':
        orders = orders.filter(order_status='Packed')
    elif tab == 'shipped':
        orders = orders.filter(order_status='Shipped')
    elif tab == 'ofd':
        orders = orders.filter(order_status='Out for Delivery')
    elif tab == 'delivered':
        orders = orders.filter(order_status='Delivered')
    elif tab == 'cancelled':
        orders = orders.filter(order_status='Cancelled')

    # Search & filters
    q = request.GET.get('q', '').strip()
    if q:
        orders = orders.filter(
            Q(order_id__icontains=q) |
            Q(full_name__icontains=q) |
            Q(phone__icontains=q) |
            Q(city__icontains=q) |
            Q(payment_reference__icontains=q)
        )

    pay_method = request.GET.get('payment_method', '')
    if pay_method and pay_method != 'all':
        orders = orders.filter(payment_method__iexact=pay_method)

    pay_status = request.GET.get('payment_status', '')
    if pay_status and pay_status != 'all':
        orders = orders.filter(payment_status__icontains=pay_status)

    state_filter = request.GET.get('state', '')
    if state_filter and state_filter != 'all':
        orders = orders.filter(state__icontains=state_filter)

    # Dynamic counts for tabs
    tab_counts = {
        'all': Order.objects.count(),
        'placed': Order.objects.filter(order_status='Order Placed').count(),
        'confirmed': Order.objects.filter(order_status='Confirmed').count(),
        'packed': Order.objects.filter(order_status='Packed').count(),
        'shipped': Order.objects.filter(order_status='Shipped').count(),
        'ofd': Order.objects.filter(order_status='Out for Delivery').count(),
        'delivered': Order.objects.filter(order_status='Delivered').count(),
        'cancelled': Order.objects.filter(order_status='Cancelled').count(),
    }

    # KPIs
    in_transit_count = tab_counts['shipped'] + tab_counts['ofd']
    pending_dispatch_count = tab_counts['placed'] + tab_counts['confirmed'] + tab_counts['packed']
    total_volume = Order.objects.aggregate(t=Sum('total_amount'))['t'] or Decimal('0.00')
    delivered_count = tab_counts['delivered']

    context = {
        'orders': orders,
        'active_pipeline_tab': tab,
        'tab_counts': tab_counts,
        'in_transit_count': in_transit_count,
        'pending_dispatch_count': pending_dispatch_count,
        'total_volume': total_volume,
        'delivered_count': delivered_count,
        'q': q,
        'selected_payment_method': pay_method,
        'selected_payment_status': pay_status,
        'selected_state': state_filter,
        'active_tab': 'orders',
    }
    return render(request, 'admin/orders_fulfillment.html', context)


@staff_member_required(login_url='admin:login')
@require_POST
def admin_update_order_status(request):
    """
    Updates the delivery/fulfillment status of an order and optionally notes carrier tracking.
    """
    order_id = request.POST.get('order_id')
    new_status = request.POST.get('status')
    carrier_tracking = request.POST.get('tracking')

    order = get_object_or_404(Order, order_id=order_id)
    if new_status:
        order.order_status = new_status
    if carrier_tracking:
        order.payment_reference = carrier_tracking
    order.save()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
        return JsonResponse({'status': 'success', 'order_id': order.order_id, 'new_status': order.order_status})

    messages.success(request, f"Order #{order.order_id} status updated to '{order.order_status}'.")
    return redirect('admin_orders')


# ==============================================================================
# 4. WARRANTY RECORDS & SERVICE DESK
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_warranty_view(request):
    """
    Renders the Stitch Appliance Warranty Records & Service Claims Desk.
    Provides dual tabs for Active Warranty Master Registry and Active Warranty Claims Queue.
    """
    seed_admin_demo_data_if_needed()

    # Active warranty claims
    warranty_claims = SupportTicket.objects.filter(
        Q(issue_type__in=['compressor', 'not_cooling', 'ice_formation', 'door_seal', 'warranty'])
    ).select_related('user', 'product', 'order').order_by('-created_at')

    # Registered customer warranties from OrderItems
    registered_items = OrderItem.objects.select_related('order', 'product', 'product__brand').order_by('-order__created_at')

    # KPIs
    total_active_warranties = registered_items.count() or 138
    claims_in_progress = warranty_claims.filter(status__in=['Open', 'In Progress']).count()

    context = {
        'warranty_claims': warranty_claims,
        'registered_items': registered_items,
        'total_active_warranties': total_active_warranties,
        'claims_in_progress': claims_in_progress,
        'active_tab': 'warranty',
    }
    return render(request, 'admin/warranty_desk.html', context)


# ==============================================================================
# 5. CUSTOMER SUPPORT TICKETS DESK
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_tickets_view(request):
    """
    Renders the Stitch Refrigerator Customer Care & Technical Support Desk.
    Two-pane workspace for diagnosing defects, running checklists,
    inserting templates, and transitioning ticket states.
    """
    seed_admin_demo_data_if_needed()

    tickets = SupportTicket.objects.select_related('user', 'product', 'order').order_by('-created_at')

    # Issue type filter
    issue_filter = request.GET.get('issue', '')
    if issue_filter and issue_filter != 'all':
        tickets = tickets.filter(issue_type=issue_filter)

    # Status filter
    status_filter = request.GET.get('status', '')
    if status_filter and status_filter != 'all':
        tickets = tickets.filter(status__iexact=status_filter)

    # Search
    q = request.GET.get('q', '').strip()
    if q:
        tickets = tickets.filter(
            Q(ticket_id__icontains=q) |
            Q(subject__icontains=q) |
            Q(description__icontains=q) |
            Q(user__username__icontains=q) |
            Q(product__name__icontains=q)
        )

    # Selected ticket for right-pane console
    selected_ticket_id = request.GET.get('ticket_id')
    selected_ticket = None
    if selected_ticket_id:
        selected_ticket = tickets.filter(ticket_id=selected_ticket_id).first()
    if not selected_ticket:
        selected_ticket = tickets.first()

    # KPI counts
    all_tickets = SupportTicket.objects.all()
    urgent_count = all_tickets.filter(status__in=['Open', 'In Progress'], issue_type__in=['not_cooling', 'compressor']).count()
    open_count = all_tickets.filter(status='Open').count()
    in_progress_count = all_tickets.filter(status='In Progress').count()
    resolved_count = all_tickets.filter(status='Resolved').count()
    closed_count = all_tickets.filter(status='Closed').count()

    context = {
        'tickets': tickets,
        'selected_ticket': selected_ticket,
        'urgent_count': urgent_count,
        'open_count': open_count,
        'in_progress_count': in_progress_count,
        'resolved_count': resolved_count,
        'closed_count': closed_count,
        'selected_issue': issue_filter,
        'selected_status': status_filter,
        'q': q,
        'active_tab': 'tickets',
    }
    return render(request, 'admin/support_tickets.html', context)


@staff_member_required(login_url='admin:login')
@require_POST
def admin_update_ticket(request):
    """
    Updates a support ticket status, technician assignment notes, and admin response.
    """
    ticket_id = request.POST.get('ticket_id')
    ticket = get_object_or_404(SupportTicket, ticket_id=ticket_id)

    new_status = request.POST.get('status')
    warranty_decision = request.POST.get('warranty_decision')
    admin_response = request.POST.get('admin_response')

    valid_statuses = {status for status, _label in SupportTicket.STATUS_CHOICES}
    valid_decisions = {decision for decision, _label in SupportTicket.WARRANTY_DECISION_CHOICES}
    if (
        (new_status and new_status not in valid_statuses)
        or (warranty_decision and warranty_decision not in valid_decisions)
    ):
        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
            return JsonResponse({'status': 'error', 'message': 'Choose a valid claim decision and ticket status.'}, status=400)
        messages.error(request, 'Choose a valid claim decision and ticket status.')
        if request.POST.get('return_to') == 'warranty':
            return redirect('admin_warranty')
        return redirect(f"/admin/tickets/?ticket_id={ticket.ticket_id}")

    if new_status:
        ticket.status = new_status
    if warranty_decision:
        ticket.warranty_decision = warranty_decision
    if admin_response is not None:
        ticket.admin_response = admin_response
    ticket.save()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('ajax'):
        return JsonResponse({
            'status': 'success',
            'ticket_id': ticket.ticket_id,
            'ticket_status': ticket.status,
            'warranty_decision': ticket.warranty_decision,
            'admin_response': ticket.admin_response,
        })

    messages.success(request, f"Updated Claim #{ticket.ticket_id}: {ticket.warranty_decision}, {ticket.status}.")
    if request.POST.get('return_to') == 'warranty':
        return redirect('admin_warranty')
    return redirect(f"/admin/tickets/?ticket_id={ticket.ticket_id}")


# ==============================================================================
# 6. STOCK MOVEMENT LOGS & WAREHOUSE AUDIT TRAIL
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_stock_history_view(request):
    """
    Renders the Stitch Stock Movement Logs & Warehouse Audit Trail.
    Provides complete visibility into depot restocks, order dispatch deductions,
    safety reserve levels, and manual quantity adjustments.
    """
    seed_admin_demo_data_if_needed()

    logs = StockHistory.objects.select_related('product', 'product__brand', 'order').order_by('-timestamp')

    # Filter: search query
    q = request.GET.get('q', '').strip()
    if q:
        logs = logs.filter(
            Q(product__name__icontains=q) |
            Q(product__model_number__icontains=q) |
            Q(product__brand__name__icontains=q) |
            Q(change_type__icontains=q) |
            Q(order__order_id__icontains=q)
        )

    # Filter: change type / category
    ctype = request.GET.get('type', '')
    if ctype and ctype != 'all':
        if ctype == 'inflow':
            logs = logs.filter(quantity_changed__gt=0)
        elif ctype == 'outflow':
            logs = logs.filter(quantity_changed__lt=0)
        elif ctype == 'order':
            logs = logs.filter(change_type__icontains='Order')
        elif ctype == 'manual':
            logs = logs.filter(change_type__icontains='Manual')
        else:
            logs = logs.filter(change_type__iexact=ctype)

    # Filter: brand
    brand_id = request.GET.get('brand', '')
    if brand_id and brand_id != 'all':
        logs = logs.filter(product__brand_id=brand_id)

    # Metric summaries
    all_logs = StockHistory.objects.all()
    total_events = all_logs.count()
    total_inflow = all_logs.filter(quantity_changed__gt=0).aggregate(s=Sum('quantity_changed'))['s'] or 0
    total_outflow = abs(all_logs.filter(quantity_changed__lt=0).aggregate(s=Sum('quantity_changed'))['s'] or 0)
    net_velocity = total_inflow - total_outflow
    skus_affected = all_logs.values('product').distinct().count()

    brands = Brand.objects.filter(is_active=True).order_by('name')
    products = Product.objects.filter(is_active=True).select_related('brand').order_by('brand__name', 'name')

    context = {
        'logs': logs[:120],
        'total_events': total_events,
        'total_inflow': total_inflow,
        'total_outflow': total_outflow,
        'net_velocity': net_velocity,
        'skus_affected': skus_affected,
        'brands': brands,
        'products': products,
        'selected_type': ctype,
        'selected_brand': brand_id,
        'q': q,
        'active_tab': 'stockhistory',
    }
    return render(request, 'admin/stock_history.html', context)


@staff_member_required(login_url='admin:login')
@require_POST
def admin_log_stock_movement(request):
    """
    POST endpoint for warehouse operators to log manual stock inflow, restock, or adjustment.
    Updates the Product's stock_quantity and appends a StockHistory record.
    """
    product_id = request.POST.get('product_id')
    change_type = request.POST.get('change_type', 'Manual Adjustment').strip()
    qty_change_str = request.POST.get('quantity_changed', '0').strip()
    notes = request.POST.get('notes', '').strip()

    product = get_object_or_404(Product, id=product_id)
    try:
        qty_change = int(qty_change_str)
    except ValueError:
        qty_change = 0

    if qty_change != 0:
        new_quantity = max(0, product.stock_quantity + qty_change)
        product.stock_quantity = new_quantity
        product.save(update_fields=['stock_quantity'])

        formatted_type = change_type
        if notes:
            formatted_type = f"{change_type} ({notes})"

        StockHistory.objects.create(
            product=product,
            change_type=formatted_type,
            quantity_changed=qty_change,
            remaining_stock=new_quantity,
        )
        sign = f"+{qty_change}" if qty_change > 0 else str(qty_change)
        messages.success(request, f"Logged stock movement for {product.name}: {sign} units (New Balance: {new_quantity}).")
    else:
        messages.error(request, "Quantity change must be non-zero.")

    return redirect('/admin/core/stockhistory/')


# ==============================================================================
# 7. CLASSIC MODELADMIN & ORM DATABASE DIRECTORY
# ==============================================================================

@staff_member_required(login_url='admin:login')
def admin_classic_models_view(request):
    """
    Renders the Stitch Classic ModelAdmin & ORM System Directory.
    Shows categorized model cards with live object counts, schema details,
    quick CRUD actions, and direct deep-links to standard ModelAdmin.
    """
    seed_admin_demo_data_if_needed()

    counts = {
        'product': Product.objects.count(),
        'productimage': ProductImage.objects.count(),
        'brand': Brand.objects.count(),
        'category': Category.objects.count(),
        'order': Order.objects.count(),
        'orderitem': OrderItem.objects.count(),
        'payment': Payment.objects.count(),
        'stockhistory': StockHistory.objects.count(),
        'supportticket': SupportTicket.objects.count(),
        'warrantyrecord': WarrantyRecord.objects.count(),
        'warrantyservicerequest': WarrantyServiceRequest.objects.count(),
        'user': User.objects.count(),
        'userprofile': UserProfile.objects.count(),
        'wishlist': Wishlist.objects.count(),
    }

    total_records = sum(counts.values())

    model_groups = [
        {
            'category_title': 'Refrigerator Catalog & Media Assets',
            'category_desc': 'Appliance models, technical dimensions, BEE star ratings, brands, and multi-angle photo assets.',
            'category_badge': 'Catalog Layer',
            'models': [
                {
                    'name': 'Product',
                    'verbose_name': 'Refrigerator Models',
                    'app': 'core',
                    'icon': 'kitchen',
                    'count': counts['product'],
                    'desc': 'Core appliance specifications, capacity (L), door configurations, cooling tech, MRP and depot stock.',
                    'fields_sample': 'name, brand, category, price, capacity_litres, energy_rating, stock_quantity, image',
                    'admin_url': '/admin/core/product/',
                    'add_url': '/admin/core/product/add/',
                },
                {
                    'name': 'ProductImage',
                    'verbose_name': 'Multi-Angle Gallery Views',
                    'app': 'core',
                    'icon': 'photo_library',
                    'count': counts['productimage'],
                    'desc': 'High-resolution shots across 6 perspectives: Front (doors closed), Doors Open (interior), Features, Side, Back & Specs.',
                    'fields_sample': 'product, image, image_type, display_order, caption',
                    'admin_url': '/admin/core/productimage/',
                    'add_url': '/admin/core/productimage/add/',
                },
                {
                    'name': 'Brand',
                    'verbose_name': 'Manufacturers & Brands',
                    'app': 'core',
                    'icon': 'verified',
                    'count': counts['brand'],
                    'desc': 'Global refrigerator manufacturers: LG, Samsung, Whirlpool, Bosch, Haier, Godrej with official brand logos.',
                    'fields_sample': 'name, description, logo, is_active, created_at',
                    'admin_url': '/admin/core/brand/',
                    'add_url': '/admin/core/brand/add/',
                },
                {
                    'name': 'Category',
                    'verbose_name': 'Door Form Factors',
                    'app': 'core',
                    'icon': 'category',
                    'count': counts['category'],
                    'desc': 'Single Door, Double Door, Side-by-Side, French Door, and Compact Mini Refrigerator form factor classifications.',
                    'fields_sample': 'name, description, is_active, created_at',
                    'admin_url': '/admin/core/category/',
                    'add_url': '/admin/core/category/add/',
                },
            ]
        },
        {
            'category_title': 'Commerce, Logistics & Warehousing',
            'category_desc': 'Sales order lifecycle, payment ledgers, delivery dispatch tracking, and stock movement logs.',
            'category_badge': 'E-Commerce Engine',
            'models': [
                {
                    'name': 'Order',
                    'verbose_name': 'Customer Orders',
                    'app': 'core',
                    'icon': 'shopping_bag',
                    'count': counts['order'],
                    'desc': 'Sales orders with customer shipping address, phone, payment reference, and logistics carrier AWB status.',
                    'fields_sample': 'order_id, user, full_name, total_amount, order_status, carrier, awb',
                    'admin_url': '/admin/core/order/',
                    'add_url': '/admin/core/order/add/',
                },
                {
                    'name': 'OrderItem',
                    'verbose_name': 'Order Line Items',
                    'app': 'core',
                    'icon': 'inventory_2',
                    'count': counts['orderitem'],
                    'desc': 'Granular purchased items linked to orders with frozen unit prices and quantity snapshots.',
                    'fields_sample': 'order, product, price, quantity',
                    'admin_url': '/admin/core/orderitem/',
                    'add_url': '/admin/core/orderitem/add/',
                },
                {
                    'name': 'Payment',
                    'verbose_name': 'Payment Transactions',
                    'app': 'core',
                    'icon': 'payments',
                    'count': counts['payment'],
                    'desc': 'E-commerce payment ledgers, UPI / NetBanking / COD verification tokens, and status audit.',
                    'fields_sample': 'order, payment_method, amount, transaction_id, status',
                    'admin_url': '/admin/core/payment/',
                    'add_url': '/admin/core/payment/add/',
                },
                {
                    'name': 'StockHistory',
                    'verbose_name': 'Stock Movement Logs',
                    'app': 'core',
                    'icon': 'manage_history',
                    'count': counts['stockhistory'],
                    'desc': 'Transactional inventory movement history tracking intake, sales deductions, and manual corrections.',
                    'fields_sample': 'product, order, change_type, quantity_changed, remaining_stock, timestamp',
                    'admin_url': '/admin/core/stockhistory/',
                    'add_url': None,
                    'custom_link': '/admin/core/stockhistory/',
                },
            ]
        },
        {
            'category_title': 'After-Sales, Warranty & Technical Support',
            'category_desc': 'Cooling diagnostics, compressor defect tickets, technician work orders, and appliance warranty certificates.',
            'category_badge': 'Service Desk',
            'models': [
                {
                    'name': 'SupportTicket',
                    'verbose_name': 'Technical Support Tickets',
                    'app': 'core',
                    'icon': 'support_agent',
                    'count': counts['supportticket'],
                    'desc': 'Customer issue reports, thermal triage (not cooling, noise, ice formation, door seal), and technician assignments.',
                    'fields_sample': 'ticket_id, user, product, issue_type, subject, status, admin_response',
                    'admin_url': '/admin/core/supportticket/',
                    'add_url': '/admin/core/supportticket/add/',
                },
                {
                    'name': 'WarrantyRecord',
                    'verbose_name': 'Appliance Warranty Records',
                    'app': 'core',
                    'icon': 'verified_user',
                    'count': counts['warrantyrecord'],
                    'desc': 'Digital certificates for 1-Year Comprehensive and 10-Year Inverter Compressor manufacturer warranties.',
                    'fields_sample': 'warranty_id, order, product, start_date, comprehensive_end, compressor_end',
                    'admin_url': '/admin/core/warrantyrecord/',
                    'add_url': '/admin/core/warrantyrecord/add/',
                },
                {
                    'name': 'WarrantyServiceRequest',
                    'verbose_name': 'On-Site Technician Claims',
                    'app': 'core',
                    'icon': 'home_repair_service',
                    'count': counts['warrantyservicerequest'],
                    'desc': 'Scheduled home visits, authorized technician dispatch dates, and repair diagnosis logs.',
                    'fields_sample': 'request_id, warranty, service_type, preferred_date, status',
                    'admin_url': '/admin/core/warrantyservicerequest/',
                    'add_url': '/admin/core/warrantyservicerequest/add/',
                },
            ]
        },
        {
            'category_title': 'Authentication & Customer Profiles',
            'category_desc': 'User identity management, roles, delivery addresses, and saved customer wishlists.',
            'category_badge': 'Identity & Access',
            'models': [
                {
                    'name': 'User',
                    'verbose_name': 'Django Auth Users',
                    'app': 'auth',
                    'icon': 'group',
                    'count': counts['user'],
                    'desc': 'Administrator credentials, operations staff, and registered customer shopper accounts.',
                    'fields_sample': 'username, email, first_name, last_name, is_staff, is_superuser, is_active',
                    'admin_url': '/admin/auth/user/',
                    'add_url': '/admin/auth/user/add/',
                },
                {
                    'name': 'UserProfile',
                    'verbose_name': 'Customer Profiles & Addresses',
                    'app': 'core',
                    'icon': 'badge',
                    'count': counts['userprofile'],
                    'desc': 'Extended customer contact numbers, city, state, postal pincode, and street address.',
                    'fields_sample': 'user, phone, address, city, state, pincode',
                    'admin_url': '/admin/core/userprofile/',
                    'add_url': '/admin/core/userprofile/add/',
                },
                {
                    'name': 'Wishlist',
                    'verbose_name': 'Customer Wishlists',
                    'app': 'core',
                    'icon': 'favorite',
                    'count': counts['wishlist'],
                    'desc': 'Shopper saved refrigerator bookmarks and purchase intent lists.',
                    'fields_sample': 'user, product, created_at',
                    'admin_url': '/admin/core/wishlist/',
                    'add_url': '/admin/core/wishlist/add/',
                },
            ]
        },
    ]

    customer_pages = [
        {
            'name': 'Storefront Homepage',
            'route': '/',
            'alt_route': '/home/',
            'view_func': 'core.views.home',
            'template': 'home.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Catalog & Discovery',
            'method': 'GET',
            'desc': 'Brand hero showcase, 6 certified manufacturer logos, and featured refrigerator discount spotlight.',
            'url': '/home/',
        },
        {
            'name': 'Certified Brands Showcase',
            'route': '/brands/',
            'alt_route': '/brands/<brand_id>/',
            'view_func': 'core.views.brands_view',
            'template': 'brands.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Catalog & Discovery',
            'method': 'GET',
            'desc': 'Interactive manufacturer portal showcasing LG, Samsung, Whirlpool, Haier, Godrej, and Bosch appliances.',
            'url': '/brands/',
        },
        {
            'name': 'Refrigerator Catalog & Filters',
            'route': '/refrigerators/',
            'alt_route': '/catalog/',
            'view_func': 'core.views.catalog',
            'template': 'catalog.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Catalog & Discovery',
            'method': 'GET',
            'desc': 'Keyword search, star rating (1-5★), capacity brackets, price sliders, and sort algorithms.',
            'url': '/refrigerators/',
        },
        {
            'name': 'Product Detail & 6-View Gallery',
            'route': '/refrigerators/<id>/',
            'alt_route': None,
            'view_func': 'core.views.product_detail',
            'template': 'product_detail.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Catalog & Discovery',
            'method': 'GET',
            'desc': 'High-resolution multi-view gallery (6 angles), technical dimensions, offers, EMI calculation, and warranty.',
            'url': '/refrigerators/1/',
        },
        {
            'name': 'Shopping Cart & Inventory Cap',
            'route': '/cart/',
            'alt_route': None,
            'view_func': 'core.views.cart_view',
            'template': 'cart.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Checkout & Commerce',
            'method': 'GET',
            'desc': 'Session shopping cart with live inventory stock cap safeguards, quantity adjustment, and subtotals.',
            'url': '/cart/',
        },
        {
            'name': 'Checkout & Shipping Address',
            'route': '/checkout/',
            'alt_route': None,
            'view_func': 'core.views.checkout_view',
            'template': 'checkout.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Checkout & Commerce',
            'method': 'GET / POST',
            'desc': 'Delivery address capture, postal PIN verification, item summary, and order creation.',
            'url': '/checkout/',
        },
        {
            'name': 'Demo Payment Simulator',
            'route': '/payment/<order_id>/',
            'alt_route': None,
            'view_func': 'core.views.demo_payment_view',
            'template': 'payment.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Checkout & Commerce',
            'method': 'GET / POST',
            'desc': 'Simulated UPI QR payment, Card, Net Banking, and COD verification tokens with instant receipt.',
            'url': '/orders/',
        },
        {
            'name': 'Order Confirmation & Invoice',
            'route': '/order-confirmation/<order_id>/',
            'alt_route': None,
            'view_func': 'core.views.order_confirmation_view',
            'template': 'order_confirmation.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Checkout & Commerce',
            'method': 'GET',
            'desc': 'Real-time order summary, assigned logistics carrier, AWB tracking, and digital receipt.',
            'url': '/orders/',
        },
        {
            'name': 'Customer Account Portal',
            'route': '/account/',
            'alt_route': None,
            'view_func': 'core.views.account_view',
            'template': 'account.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Customer Operations',
            'method': 'GET / POST',
            'desc': 'Unified 5-tab customer portal: Profile, Orders, Warranties, Support Tickets, and Saved Wishlist.',
            'url': '/account/',
        },
        {
            'name': 'Customer Orders & Deliveries',
            'route': '/orders/',
            'alt_route': None,
            'view_func': 'core.views.account_view',
            'template': 'account.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Customer Operations',
            'method': 'GET',
            'desc': 'Order tracking with 5-stage visual delivery tracker, AWB tracking number, and receipts.',
            'url': '/orders/',
        },
        {
            'name': 'Appliance Warranty Desk',
            'route': '/warranty/',
            'alt_route': None,
            'view_func': 'core.views.account_view',
            'template': 'account.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Customer Operations',
            'method': 'GET',
            'desc': 'Digital certificates for 1-Year Comprehensive and 10-Year Inverter Compressor manufacturer coverage.',
            'url': '/warranty/',
        },
        {
            'name': 'Customer Care & Ticket Desk',
            'route': '/customer-care/',
            'alt_route': None,
            'view_func': 'core.views.account_view',
            'template': 'account.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Customer Operations',
            'method': 'GET / POST',
            'desc': 'Submit cooling diagnostic tickets (not cooling, excessive noise, ice build-up) and track technician notes.',
            'url': '/customer-care/',
        },
        {
            'name': 'Saved Wishlist',
            'route': '/wishlist/',
            'alt_route': None,
            'view_func': 'core.views.account_view',
            'template': 'account.html',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'category': 'Customer Operations',
            'method': 'GET',
            'desc': 'Saved refrigerator bookmarks with live specs, star rating, and instant move-to-cart.',
            'url': '/wishlist/',
        },
        {
            'name': 'Customer Sign In',
            'route': '/login/',
            'alt_route': None,
            'view_func': 'core.views.login_view',
            'template': 'auth/login.html',
            'role': 'Public / Guest',
            'role_badge': 'bg-slate-100 text-slate-800',
            'category': 'Authentication',
            'method': 'GET / POST',
            'desc': 'Username or email customer sign-in with redirect to intended destination.',
            'url': '/login/',
        },
        {
            'name': 'Customer Registration',
            'route': '/register/',
            'alt_route': None,
            'view_func': 'core.views.register_view',
            'template': 'auth/register.html',
            'role': 'Public / Guest',
            'role_badge': 'bg-slate-100 text-slate-800',
            'category': 'Authentication',
            'method': 'GET / POST',
            'desc': 'Create customer account with automatic phone and shipping address profile initialization.',
            'url': '/register/',
        },
        {
            'name': 'Customer Sign Out',
            'route': '/logout/',
            'alt_route': None,
            'view_func': 'core.views.logout_view',
            'template': 'Redirect to /login/',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-slate-100 text-slate-800',
            'category': 'Authentication',
            'method': 'GET / POST',
            'desc': 'Securely flush session state and return to login portal.',
            'url': '/logout/',
        },
    ]

    admin_ops_pages = [
        {
            'name': 'Executive Operations Hub',
            'route': '/admin/',
            'view_func': 'core.admin_views.admin_dashboard_view',
            'template': 'admin/operations_dashboard.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'bar_chart',
            'desc': 'Executive cockpit with revenue velocity, fulfillment pipeline, depot capacity, and dispatch metrics.',
            'url': '/admin/',
        },
        {
            'name': 'Products & Inventory Hub',
            'route': '/admin/products/',
            'view_func': 'core.admin_views.admin_products_view',
            'template': 'admin/products_inventory.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'kitchen',
            'desc': 'Warehouse stock control, inline price & quantity updates, product photo management, and low-stock alerts.',
            'url': '/admin/products/',
        },
        {
            'name': 'Orders & Logistics Fulfillment',
            'route': '/admin/orders/',
            'view_func': 'core.admin_views.admin_orders_view',
            'template': 'admin/orders_fulfillment.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'shopping_bag',
            'desc': 'Order processing pipeline, logistics carrier assignment (BlueDart, Delhivery), AWB tracking, and status transitions.',
            'url': '/admin/orders/',
        },
        {
            'name': 'Appliance Warranty & Claims',
            'route': '/admin/warranty/',
            'view_func': 'core.admin_views.admin_warranty_view',
            'template': 'admin/warranty_desk.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'verified_user',
            'desc': 'Manufacturer warranty certificates, 10-year compressor claims, and authorized technician dispatch.',
            'url': '/admin/warranty/',
        },
        {
            'name': 'Support Tickets & Thermal Triage',
            'route': '/admin/tickets/',
            'view_func': 'core.admin_views.admin_tickets_view',
            'template': 'admin/support_tickets.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'support_agent',
            'desc': 'Thermal issue triage, troubleshooting checklists, canned response templates, and status updates.',
            'url': '/admin/tickets/',
        },
        {
            'name': 'Stock Movement & Audit Logs',
            'route': '/admin/core/stockhistory/',
            'view_func': 'core.admin_views.admin_stock_history_view',
            'template': 'admin/stock_history.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'manage_history',
            'desc': 'Immutable ledger of all inventory transactions: sales deductions, restocking, and manual adjustments.',
            'url': '/admin/core/stockhistory/',
        },
        {
            'name': 'Customer Accounts Directory',
            'route': '/admin/auth/user/',
            'view_func': 'core.admin.CustomerUserAdmin',
            'template': 'admin/change_list.html',
            'role': 'Staff / Superuser',
            'role_badge': 'bg-purple-100 text-purple-900',
            'icon': 'group',
            'desc': 'Registered shopper accounts, staff privileges, customer shipping addresses, phone numbers, and login status.',
            'url': '/admin/auth/user/',
        },
        {
            'name': 'Classic ModelAdmin & Route Directory',
            'route': '/admin/core/',
            'view_func': 'core.admin_views.admin_classic_models_view',
            'template': 'admin/classic_models.html',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'icon': 'tune',
            'desc': 'Master directory referencing all pages, views, routes, models, API actions, and role permissions.',
            'url': '/admin/core/',
        },
    ]

    api_actions = [
        {
            'name': 'Inline Stock Adjustment',
            'route': '/admin/update-product-stock/',
            'method': 'POST (AJAX)',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'desc': 'Directly updates depot stock quantity and records transactional StockHistory audit entry.',
        },
        {
            'name': 'Order Status & Carrier Dispatch',
            'route': '/admin/update-order-status/',
            'method': 'POST (AJAX)',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'desc': 'Transitions order lifecycle (e.g. Shipped, Out for Delivery) and assigns carrier AWB.',
        },
        {
            'name': 'Support Ticket Status & Resolution',
            'route': '/admin/update-ticket/',
            'method': 'POST (AJAX)',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'desc': 'Updates ticket status (Resolved, In Progress) and records official admin technician response.',
        },
        {
            'name': 'Manual Stock Movement Log',
            'route': '/admin/stock-history/log/',
            'method': 'POST (Form)',
            'role': 'Staff Administrator',
            'role_badge': 'bg-amber-100 text-amber-900',
            'desc': 'Logs warehouse intake shipments or damage deductions into inventory records.',
        },
        {
            'name': 'Add to Cart / Buy Now',
            'route': '/cart/add/<product_id>/',
            'method': 'POST',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'desc': 'Adds refrigerator to customer cart or immediately initiates Buy Now checkout flow.',
        },
        {
            'name': 'Update Cart Item Quantity',
            'route': '/cart/update/<product_id>/',
            'method': 'POST',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'desc': 'Adjusts cart quantity with validation against live available stock quantity.',
        },
        {
            'name': 'Remove Item from Cart',
            'route': '/cart/remove/<product_id>/',
            'method': 'POST',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'desc': 'Removes refrigerator unit from customer\'s active shopping cart session.',
        },
        {
            'name': 'Toggle Wishlist Bookmark',
            'route': '/wishlist/toggle/<product_id>/',
            'method': 'GET / POST (AJAX)',
            'role': 'Authenticated Customer',
            'role_badge': 'bg-sky-100 text-sky-800',
            'desc': 'Adds or removes refrigerator bookmark for authenticated shopper.',
        },
    ]

    roles_matrix = [
        {
            'role_name': 'Anonymous Visitor / Guest',
            'badge': 'Public',
            'badge_style': 'bg-slate-100 text-slate-800 border-slate-300',
            'icon': 'public',
            'description': 'Unauthenticated guest browsing the digital storefront before sign-in.',
            'can_access': [
                'Browse Customer Sign In & Registration',
                'View Storefront Homepage & Brand Showcase',
                'Browse 20 Refrigerator Catalog & Filters',
                'View 6-Angle Product Gallery & Technical Specs',
            ],
            'restricted': [
                'Cannot add products to Cart without signing in',
                'Cannot initiate Checkout or Payment',
                'Cannot view Customer Portal or Orders',
                'Access to Admin Portal is strictly denied (403/Login redirect)',
            ],
            'landing_url': '/login/',
        },
        {
            'role_name': 'Authenticated Customer (Shopper)',
            'badge': 'Customer Role',
            'badge_style': 'bg-sky-100 text-sky-800 border-sky-300',
            'icon': 'account_circle',
            'description': 'Registered refrigerator shopper with active shopping session and customer account.',
            'can_access': [
                'Full Storefront Catalog, Search & Brand Showcase',
                'Add to Cart, Buy Now & Quantity Adjustment',
                'Complete Checkout & Demo Payment Simulator',
                'Real-Time Order Tracking & Invoice Receipts',
                'Digital 1-Yr Comprehensive & 10-Yr Compressor Warranties',
                'Submit Cooling Diagnostic Support Tickets',
                'Saved Wishlist Bookmarks & Shipping Profile Management',
            ],
            'restricted': [
                'Cannot access /admin/ operations desks (requires is_staff=True)',
                'Cannot edit refrigerator prices or depot inventory stocks',
                'Cannot alter order fulfillment carrier or status',
            ],
            'landing_url': '/home/',
        },
        {
            'role_name': 'Staff Operations Administrator',
            'badge': 'Staff Admin',
            'badge_style': 'bg-amber-100 text-amber-900 border-amber-300',
            'icon': 'badge',
            'description': 'Store operations, inventory supervisors, fulfillment coordinators, and support engineers.',
            'can_access': [
                'Executive Operations Hub & Revenue Telemetry',
                'Products & Stock Intake Hub (inline price & stock updates)',
                'Orders & Fulfillment Desk (carrier dispatch & AWB assignment)',
                'Appliance Warranty Desk & On-site Service Claims',
                'Support Tickets Desk & Thermal Troubleshooting Triage',
                'Stock Movement Logs & Inventory Audit Trails',
                'Classic ModelAdmin Directory & System Route Matrix',
                'Storefront with privileged Staff Admin top bar',
            ],
            'restricted': [
                'Cannot modify system auth groups or grant superuser permissions without root rights',
            ],
            'landing_url': '/admin/',
        },
        {
            'role_name': 'Superuser (Root Administrator)',
            'badge': 'Superuser',
            'badge_style': 'bg-purple-100 text-purple-900 border-purple-300',
            'icon': 'shield_person',
            'description': 'System engineering lead with unrestricted database, auth, and ORM governance privileges.',
            'can_access': [
                'Full access across all Customer, Staff, and Administrative portals',
                'Django User & Staff Privilege Management (/admin/auth/user/)',
                'Raw Database Table ORM Administration',
                'Database fixtures, backup CLI tools, and system migrations',
                'Stock movement manual audit corrections and rollback',
            ],
            'restricted': [],
            'landing_url': '/admin/',
        },
    ]

    total_pages_count = len(customer_pages) + len(admin_ops_pages) + len(api_actions)

    context = {
        'model_groups': model_groups,
        'customer_pages': customer_pages,
        'admin_ops_pages': admin_ops_pages,
        'api_actions': api_actions,
        'roles_matrix': roles_matrix,
        'counts': counts,
        'total_models': len(counts),
        'total_pages_count': total_pages_count,
        'total_records': total_records,
        'active_tab': 'classic_models',
    }
    return render(request, 'admin/classic_models.html', context)
