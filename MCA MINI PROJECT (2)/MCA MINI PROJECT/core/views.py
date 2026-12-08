"""
FridgeSmart - Core Controller Views

This module implements the business logic and user request handlers for FridgeSmart:
- Customer Authentication: Registration, login with username or email, and logout.
- Homepage: Hero presentation, featured refrigerators, and brand logos.
- Brands Showcase: Filter and browse refrigerators by specific brand.
- Refrigerator Catalog: Search by keywords, multi-criteria filtering (brand, category, star rating, capacity, price), and sorting.
- Product Details: Four-photo refrigerator gallery, technical specs, offers, EMI calculations, and warranty details.
- Wishlist: Toggle favorites via standard or AJAX requests.
- Customer Profile: Account and shipping address management.
- Shopping Cart: Session-based cart with Add to Cart, Buy Now, quantity adjustments, and stock checks.
- Checkout & Demo Payment: Address capture, order generation, payment simulation, stock deduction, and order confirmation.
"""

import datetime
import uuid
import base64
from io import BytesIO
import qrcode
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count, CharField, Value, Exists, OuterRef, BooleanField
from django.db.models.functions import Cast, Lower, Replace
from django.http import JsonResponse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Brand, Category, Product, UserProfile, Order, OrderItem, Payment, StockHistory, Wishlist, SupportTicket
from .forms import UserRegistrationForm, UserProfileForm, CheckoutForm


def _with_wishlist_status(request, products):
    if request.user.is_authenticated:
        return products.annotate(
            is_wishlisted=Exists(
                Wishlist.objects.filter(user=request.user, product_id=OuterRef('pk'))
            )
        )
    return products.annotate(is_wishlisted=Value(False, output_field=BooleanField()))



# ==============================================================================
# 1. HOMEPAGE
# ==============================================================================

def home(request):
    """
    Renders the FridgeSmart homepage.
    Showcases top picks, certified brand partners, and hero product highlights.
    """
    brands = Brand.objects.filter(is_active=True).prefetch_related('products')
    featured_refrigerators = _with_wishlist_status(
        request,
        Product.objects.filter(is_active=True).order_by('-discount', '-id')[:8],
    )

    context = {
        'brands': brands,
        'featured_refrigerators': featured_refrigerators,
    }
    return render(request, 'home.html', context)


# ==============================================================================
# 2. BRANDS SHOWCASE
# ==============================================================================

def brands_view(request, brand_id=None):
    """
    Simple, professional Brands page displaying LG, Samsung, Whirlpool, Haier, Godrej, and Bosch.
    When a user selects a brand, displays refrigerators belonging to that brand.
    """
    all_brands = Brand.objects.filter(is_active=True).prefetch_related('products')
    selected_brand = None

    brand_param = request.GET.get('brand')
    if brand_id:
        selected_brand = Brand.objects.filter(id=brand_id, is_active=True).first()
    elif brand_param:
        if brand_param.isdigit():
            selected_brand = Brand.objects.filter(id=int(brand_param), is_active=True).first()
        else:
            selected_brand = Brand.objects.filter(name__iexact=brand_param, is_active=True).first()

    if selected_brand:
        products = Product.objects.filter(brand=selected_brand, is_active=True).order_by('price')
    else:
        products = Product.objects.filter(is_active=True).order_by('brand__name', 'price')
    products = _with_wishlist_status(request, products)

    context = {
        'all_brands': all_brands,
        'selected_brand': selected_brand,
        'products': products,
    }
    return render(request, 'brands.html', context)


# Maintain backward compatibility alias
brand_showcase_view = brands_view


# ==============================================================================
# 3. REFRIGERATOR CATALOG (SEARCH & FILTERS)
# ==============================================================================

def catalog(request):
    """
    Professional refrigerator listing page with search and simple filters.
    Maximum 20 refrigerators.
    """
    products = Product.objects.filter(is_active=True)

    # 1. Search Query
    q = ' '.join(request.GET.get('q', '').split())
    if q:
        products = products.annotate(
            search_brand_compact=Lower(
                Replace(
                    Replace('brand__name', Value('-'), Value('')),
                    Value(' '),
                    Value(''),
                )
            ),
            search_model_compact=Lower(
                Replace(
                    Replace('model_number', Value('-'), Value('')),
                    Value(' '),
                    Value(''),
                )
            ),
            search_capacity=Cast('capacity_litres', output_field=CharField()),
        )
        for term in q.split():
            term_compact = ''.join(character for character in term if character.isalnum()).lower()
            term_filter = (
                Q(name__icontains=term) |
                Q(brand__name__icontains=term) |
                Q(model_number__icontains=term) |
                Q(cooling_technology__icontains=term) |
                Q(search_capacity__icontains=term)
            )
            if term_compact:
                term_filter |= (
                    Q(search_brand_compact__icontains=term_compact) |
                    Q(search_model_compact__icontains=term_compact)
                )
            products = products.filter(term_filter)

    # 2. Filters
    selected_brand = request.GET.get('brand', '')
    if selected_brand:
        if str(selected_brand).isdigit():
            products = products.filter(brand__id=selected_brand)
        else:
            products = products.filter(brand__name__iexact=selected_brand)

    selected_category = request.GET.get('category', '')
    if selected_category:
        if str(selected_category).isdigit():
            products = products.filter(category__id=selected_category)
        else:
            products = products.filter(category__name__iexact=selected_category)

    selected_rating = request.GET.get('stars', '')
    if selected_rating:
        products = products.filter(energy_rating=selected_rating)

    # 3. Capacity Range Filter
    cap_range = request.GET.get('capacity', '')
    if cap_range == 'under_200':
        products = products.filter(capacity_litres__lt=200)
    elif cap_range == '200_300':
        products = products.filter(capacity_litres__gte=200, capacity_litres__lte=300)
    elif cap_range == '300_450':
        products = products.filter(capacity_litres__gt=300, capacity_litres__lte=450)
    elif cap_range == 'above_450':
        products = products.filter(capacity_litres__gt=450)

    # 4. Price Range Filter (Supports official LG India ec_price=min-max and legacy price_range)
    ec_price = request.GET.get('ec_price', '').strip()
    price_range = request.GET.get('price_range', '').strip()
    custom_price_parts = ec_price.split('-', 1) if ec_price else []
    custom_price_min = custom_price_parts[0] if custom_price_parts else ''
    custom_price_max = custom_price_parts[1] if len(custom_price_parts) > 1 else ''

    if ec_price and '-' in ec_price:
        try:
            parts = ec_price.split('-')
            if parts[0] != '':
                products = products.filter(price__gte=float(parts[0]))
            if len(parts) > 1 and parts[1] != '':
                products = products.filter(price__lte=float(parts[1]))
        except (ValueError, IndexError):
            pass
    elif price_range:
        if price_range == 'under_20k':
            products = products.filter(price__lt=20000)
        elif price_range == '20k_35k':
            products = products.filter(price__gte=20000, price__lte=35000)
        elif price_range == '35k_60k':
            products = products.filter(price__gt=35000, price__lte=60000)
        elif price_range == 'above_60k':
            products = products.filter(price__gt=60000)

    # 5. Sorting
    sort = request.GET.get('sort', 'popular')
    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'capacity_desc':
        products = products.order_by('-capacity_litres')
    elif sort == 'newest':
        products = products.order_by('-created_at')
    else:
        products = products.order_by('-discount', '-id')
    products = _with_wishlist_status(request, products)

    brands = Brand.objects.filter(is_active=True).annotate(prod_count=Count('products', filter=Q(products__is_active=True)))
    categories = Category.objects.filter(is_active=True).annotate(prod_count=Count('products', filter=Q(products__is_active=True)))

    # Construct active filters list for dismissible chips
    active_filters = []
    if q:
        active_filters.append({'key': 'q', 'label': f'Search: "{q}"', 'val': q})
    if selected_brand:
        b_match = brands.filter(id=selected_brand).first() if str(selected_brand).isdigit() else brands.filter(name__iexact=selected_brand).first()
        b_name = b_match.name if b_match else selected_brand
        active_filters.append({'key': 'brand', 'label': f'Brand: {b_name}', 'val': selected_brand})
    if selected_category:
        c_match = categories.filter(id=selected_category).first() if str(selected_category).isdigit() else categories.filter(name__iexact=selected_category).first()
        c_name = c_match.name if c_match else selected_category
        active_filters.append({'key': 'category', 'label': f'Type: {c_name}', 'val': selected_category})
    if selected_rating:
        active_filters.append({'key': 'stars', 'label': f'{selected_rating} Star BEE', 'val': selected_rating})
    if cap_range:
        cap_labels = {'under_200': 'Under 200L', '200_300': '200L – 300L', '300_450': '300L – 450L', 'above_450': 'Above 450L'}
        active_filters.append({'key': 'capacity', 'label': cap_labels.get(cap_range, cap_range), 'val': cap_range})
    if ec_price:
        active_filters.append({'key': 'ec_price', 'label': f'Price: ₹{ec_price.replace("-", " – ₹")}', 'val': ec_price})
    elif price_range:
        pr_labels = {'under_20k': 'Under ₹20,000', '20k_35k': '₹20,000 – ₹35,000', '35k_60k': '₹35,000 – ₹60,000', 'above_60k': 'Above ₹60,000'}
        active_filters.append({'key': 'price_range', 'label': f'Price: {pr_labels.get(price_range, price_range)}', 'val': price_range})

    context = {
        'products': products,
        'brands': brands,
        'categories': categories,
        'total_count': products.count(),
        'total_in_database': Product.objects.filter(is_active=True).count(),
        'q': q,
        'selected_brand': selected_brand,
        'selected_category': selected_category,
        'selected_rating': selected_rating,
        'cap_range': cap_range,
        'price_range': price_range,
        'ec_price': ec_price,
        'custom_price_min': custom_price_min,
        'custom_price_max': custom_price_max,
        'sort': sort,
        'active_filters': active_filters,
    }
    return render(request, 'catalog.html', context)


# ==============================================================================
# 4. PRODUCT DETAILS & MULTI-IMAGE GALLERY
# ==============================================================================

def product_detail(request, pk):
    """
    Product details page with multi-image refrigerator gallery,
    offers, delivery checker, detailed specifications, and warranty information.
    """
    product = get_object_or_404(Product, pk=pk, is_active=True)

    is_wishlisted = False
    if request.user.is_authenticated:
        is_wishlisted = Wishlist.objects.filter(user=request.user, product=product).exists()

    # Related models (same category or brand)
    related_products = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(id=product.id)[:4]

    context = {
        'product': product,
        'gallery_views': product.gallery_views,
        'total_photos_count': product.total_photos_count,
        'related_products': related_products,
        'is_wishlisted': is_wishlisted,
    }
    return render(request, 'product_detail.html', context)


@login_required
@require_POST
def toggle_wishlist(request, product_id):
    """Toggles wishlist status for a product."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    item = Wishlist.objects.filter(user=request.user, product=product).first()
    if item:
        item.delete()
        wishlisted = False
        messages.info(request, f"{product.name} removed from your Wishlist.")
    else:
        Wishlist.objects.create(user=request.user, product=product)
        wishlisted = True
        messages.success(request, f"{product.name} added to your Wishlist.")

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('ajax'):
        count = Wishlist.objects.filter(user=request.user).count()
        return JsonResponse({'status': 'success', 'wishlisted': wishlisted, 'count': count})

    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('core:product_detail', pk=product.id)


# ==============================================================================
# 5. AUTHENTICATION & ACCOUNT
# ==============================================================================

def register_view(request):
    """Customer registration view using Django's built-in secure password hashing."""
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('/admin/')
        return redirect('core:home')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.is_staff = False
            user.is_superuser = False
            user.save()
            UserProfile.objects.get_or_create(user=user)
            messages.success(request, "Account created successfully! Please sign in with your credentials.")
            return redirect('core:login')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field.replace('_', ' ').capitalize()}: {error}")
    else:
        form = UserRegistrationForm()

    return render(request, 'auth/register.html', {'form': form})


def login_view(request):
    """
    Customer login view allowing login via username or email.
    Separates customer access from Django Admin.
    """
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('/admin/')
        return redirect('core:home')

    next_url = request.GET.get('next') or request.POST.get('next') or 'core:home'

    if request.method == 'POST':
        login_input = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        auth_username = login_input
        if '@' in login_input:
            matched_user = User.objects.filter(email__iexact=login_input).first()
            if matched_user:
                auth_username = matched_user.username

        user = authenticate(request, username=auth_username, password=password)
        if user is not None:
            if user.is_active:
                login(request, user)
                if user.is_staff:
                    return redirect('/admin/')
                messages.success(request, f"Welcome back, {user.first_name or user.username}!")
                return redirect(next_url)
            else:
                messages.error(request, "This account is inactive. Please contact administrator.")
        else:
            messages.error(request, "Invalid username/email or password. Please try again.")

    return render(request, 'auth/login.html', {'next': next_url})


def logout_view(request):
    """Customer logout view safely ending the session."""
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect('core:home')


@login_required
def account_view(request):
    """
    Unified Customer Operations & Account Hub.
    Manages customer shipping address, order tracking, digital warranty certificates,
    support ticket submissions, and saved refrigerator wishlist.
    """
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    # 1. Determine active tab from query param or matched route name
    req_tab = request.GET.get('tab', '').lower()
    match_name = request.resolver_match.url_name if request.resolver_match else ''
    
    if req_tab in ['orders', 'warranty', 'tickets', 'wishlist', 'profile']:
        active_tab = req_tab
    elif match_name == 'orders':
        active_tab = 'orders'
    elif match_name == 'warranty':
        active_tab = 'warranty'
    elif match_name == 'customer_care':
        active_tab = 'tickets'
    elif match_name == 'wishlist':
        active_tab = 'wishlist'
    else:
        active_tab = 'profile'

    # 2. Handle POST submissions
    if request.method == 'POST':
        action = request.POST.get('action', 'update_profile')

        if action == 'create_ticket':
            issue_type = request.POST.get('issue_type', 'other').strip()
            subject = request.POST.get('subject', '').strip()
            description = request.POST.get('description', '').strip()
            product_id = request.POST.get('product_id', '').strip()
            order_id = request.POST.get('order_id', '').strip()

            if not subject or not description:
                messages.error(request, "Please enter both a ticket subject and description.")
                return redirect(f"{request.path}?tab=tickets")

            product = None
            if product_id and product_id.isdigit():
                product = Product.objects.filter(id=int(product_id)).first()

            order = None
            if order_id:
                order = Order.objects.filter(order_id=order_id).first()

            ticket = SupportTicket.objects.create(
                user=request.user,
                issue_type=issue_type,
                subject=subject,
                description=description,
                product=product,
                order=order,
                status='Open'
            )
            messages.success(request, f"Support Ticket #{ticket.ticket_id} submitted successfully! Our service technicians will inspect your request.")
            return redirect(f"{request.path}?tab=tickets")

        elif action == 'update_profile':
            form = UserProfileForm(request.POST, instance=profile)
            if form.is_valid():
                form.save()
                request.user.first_name = form.cleaned_data.get('first_name', request.user.first_name)
                request.user.last_name = form.cleaned_data.get('last_name', request.user.last_name)
                request.user.email = form.cleaned_data.get('email', request.user.email)
                request.user.save()
                messages.success(request, "Your profile details have been updated successfully.")
                return redirect(f"{request.path}?tab=profile")
            else:
                for field, errors in form.errors.items():
                    for err in errors:
                        messages.error(request, f"{field.capitalize()}: {err}")
    else:
        initial_data = {
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        }
        form = UserProfileForm(instance=profile, initial=initial_data)

    # 3. Fetch user orders
    user_orders = Order.objects.filter(
        Q(user=request.user) | (Q(email=request.user.email) & ~Q(email=''))
    ).prefetch_related('items__product', 'items__product__brand').order_by('-created_at')

    # 4. Compile warranty records for purchased appliances
    warranties = []
    today = timezone.now().date()
    for order in user_orders:
        for item in order.items.all():
            purchase_date = order.created_at.date()
            comp_expiry = purchase_date + datetime.timedelta(days=365)
            compressor_expiry = purchase_date + datetime.timedelta(days=3650)
            
            days_left = (comp_expiry - today).days
            is_active = days_left > 0

            warranties.append({
                'order': order,
                'item': item,
                'product': item.product,
                'purchase_date': purchase_date,
                'expiry_date': comp_expiry,
                'compressor_expiry': compressor_expiry,
                'days_left': max(0, days_left),
                'is_active': is_active,
                'product_warranty': item.product.product_warranty or '1 Year Comprehensive',
                'compressor_warranty': item.product.compressor_warranty or '10 Years Inverter Compressor',
            })

    # 5. Fetch user support tickets
    user_tickets = SupportTicket.objects.filter(user=request.user).select_related('product', 'order').order_by('-created_at')

    # 6. Fetch user wishlist
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product__brand', 'product__category').order_by('-created_at')

    # 7. Products owned by customer for ticket dropdown
    owned_products = []
    seen_pids = set()
    for o in user_orders:
        for it in o.items.all():
            if it.product.id not in seen_pids:
                seen_pids.add(it.product.id)
                owned_products.append(it.product)

    context = {
        'form': form,
        'profile': profile,
        'active_tab': active_tab,
        'orders': user_orders,
        'orders_count': user_orders.count(),
        'warranties': warranties,
        'warranties_count': len(warranties),
        'tickets': user_tickets,
        'tickets_count': user_tickets.count(),
        'wishlist_items': wishlist_items,
        'wishlist_count': wishlist_items.count(),
        'owned_products': owned_products,
    }
    return render(request, 'account.html', context)


# ==============================================================================
# 6. SHOPPING CART FLOW (ADD TO CART / BUY NOW / CART / UPDATE / REMOVE)
# ==============================================================================

def add_to_cart(request, product_id):
    """
    Handles Add to Cart and Buy Now actions from product details page.
    Prevents adding more units than available inventory stock.
    """
    product = get_object_or_404(Product, pk=product_id, is_active=True)

    if product.stock_quantity <= 0:
        messages.error(request, f"Sorry, {product.name} is currently out of stock.")
        return redirect('core:product_detail', pk=product.id)

    # Determine quantity requested
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        quantity = 1

    if quantity < 1:
        quantity = 1

    if quantity > product.stock_quantity:
        quantity = product.stock_quantity
        messages.warning(request, f"Quantity adjusted to available stock limit ({product.stock_quantity} units).")

    action = request.POST.get('action', 'add_to_cart')
    cart = request.session.get('cart', {})
    if not isinstance(cart, dict):
        cart = {}

    pid_str = str(product.id)

    if action == 'buy_now':
        # Buy Now flow: set item directly in cart and proceed immediately to checkout
        cart[pid_str] = quantity
        request.session['cart'] = cart
        request.session.modified = True
        return redirect('core:checkout')
    else:
        # Add to Cart flow: increment existing quantity or add new item
        current_qty = cart.get(pid_str, 0)
        new_qty = current_qty + quantity
        if new_qty > product.stock_quantity:
            new_qty = product.stock_quantity
            messages.warning(request, f"Total cart quantity capped at available stock ({product.stock_quantity} units).")
        cart[pid_str] = new_qty
        request.session['cart'] = cart
        request.session.modified = True
        messages.success(request, f"Added {product.name} (Qty: {new_qty}) to your cart.")
        return redirect('core:cart')


def cart_view(request):
    """
    Renders shopping cart page with item summary, subtotals, and total price.
    """
    cart = request.session.get('cart', {})
    if not isinstance(cart, dict):
        cart = {}

    cart_items = []
    total_amount = 0

    # Ensure items in cart match valid database products
    for pid_str, qty in list(cart.items()):
        try:
            prod = Product.objects.filter(pk=int(pid_str), is_active=True).first()
            if prod:
                qty = max(1, min(qty, prod.stock_quantity))
                subtotal = prod.price * qty
                total_amount += subtotal
                cart_items.append({
                    'product': prod,
                    'quantity': qty,
                    'subtotal': subtotal,
                    'max_stock': prod.stock_quantity,
                })
            else:
                cart.pop(pid_str, None)
        except (ValueError, TypeError):
            cart.pop(pid_str, None)

    request.session['cart'] = {str(item['product'].id): item['quantity'] for item in cart_items}
    request.session.modified = True

    context = {
        'cart_items': cart_items,
        'total_amount': total_amount,
        'cart_count': sum(item['quantity'] for item in cart_items),
    }
    return render(request, 'cart.html', context)


def update_cart(request, product_id):
    """Updates item quantity in shopping cart."""
    if request.method == 'POST':
        product = get_object_or_404(Product, pk=product_id, is_active=True)
        try:
            new_qty = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            new_qty = 1

        cart = request.session.get('cart', {})
        pid_str = str(product.id)

        if new_qty <= 0:
            cart.pop(pid_str, None)
            messages.info(request, f"Removed {product.name} from your cart.")
        else:
            if new_qty > product.stock_quantity:
                new_qty = product.stock_quantity
                messages.warning(request, f"Quantity capped to maximum available stock ({product.stock_quantity}).")
            cart[pid_str] = new_qty
            messages.success(request, f"Updated quantity for {product.name}.")

        request.session['cart'] = cart
        request.session.modified = True

    return redirect('core:cart')


def remove_from_cart(request, product_id):
    """Removes an item completely from the cart."""
    cart = request.session.get('cart', {})
    pid_str = str(product_id)
    if pid_str in cart:
        cart.pop(pid_str, None)
        request.session['cart'] = cart
        request.session.modified = True
        messages.info(request, "Refrigerator removed from your cart.")

    return redirect('core:cart')


# ==============================================================================
# 7. CHECKOUT & DEMO PAYMENT GATEWAY
# ==============================================================================

@login_required
def checkout_view(request):
    """
    Renders simple checkout screen with delivery address and order summary.
    Creates an Order in database and directs customer to Demo Payment.
    """
    cart = request.session.get('cart', {})
    if not isinstance(cart, dict) or not cart:
        messages.warning(request, "Your cart is empty. Please select a refrigerator before checkout.")
        return redirect('core:catalog')

    # Prepare cart items and calculate totals
    cart_items = []
    total_amount = 0
    for pid_str, qty in list(cart.items()):
        prod = Product.objects.filter(pk=int(pid_str), is_active=True).first()
        if prod and prod.stock_quantity > 0:
            qty = min(qty, prod.stock_quantity)
            subtotal = prod.price * qty
            total_amount += subtotal
            cart_items.append({
                'product': prod,
                'quantity': qty,
                'subtotal': subtotal,
            })

    if not cart_items:
        messages.error(request, "Selected refrigerator is currently out of stock.")
        return redirect('core:catalog')

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            # Update user profile shipping details for future orders
            profile.phone = form.cleaned_data['phone']
            profile.address = form.cleaned_data['address']
            profile.city = form.cleaned_data['city']
            profile.state = form.cleaned_data['state']
            profile.pincode = form.cleaned_data['pincode']
            profile.save()

            # Create Order
            order = Order.objects.create(
                user=request.user,
                full_name=form.cleaned_data['full_name'],
                email=form.cleaned_data['email'],
                phone=form.cleaned_data['phone'],
                address=form.cleaned_data['address'],
                city=form.cleaned_data['city'],
                state=form.cleaned_data['state'],
                pincode=form.cleaned_data['pincode'],
                subtotal=total_amount,
                delivery_charge=0.00,
                total_amount=total_amount,
                order_status='Pending Payment',
                payment_method='UPI',
                payment_status='Pending',
            )

            # Create OrderItem records
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    price=item['product'].price,
                    quantity=item['quantity']
                )

            return redirect('core:demo_payment', order_id=order.order_id)
    else:
        full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
        initial_data = {
            'full_name': full_name,
            'email': request.user.email,
            'phone': profile.phone,
            'address': profile.address,
            'city': profile.city,
            'state': profile.state,
            'pincode': profile.pincode,
        }
        form = CheckoutForm(initial=initial_data)

    context = {
        'form': form,
        'cart_items': cart_items,
        'subtotal': total_amount,
        'total_amount': total_amount,
    }
    return render(request, 'checkout.html', context)


@login_required
def demo_payment_view(request, order_id):
    """
    Simulated Demo Payment Gateway.
    Supports UPI, Credit/Debit Card, and Cash on Delivery.
    Simulates transaction success, reduces stock, and generates Payment record.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user)

    if order.payment_status == 'Completed':
        return redirect('core:order_confirmation', order_id=order.order_id)

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method', 'UPI')
        demo_ref = ""

        if payment_method == 'UPI':
            upi_apps = {
                'gpay': 'Google Pay',
                'phonepe': 'PhonePe',
                'amazon_pay': 'Amazon Pay',
            }
            selected_app = upi_apps.get(request.POST.get('upi_app', ''))
            demo_ref = (
                f"UPI payment simulation ({selected_app})"
                if selected_app
                else "UPI payment simulation"
            )
            payment_status_text = 'Completed'
        elif payment_method == 'CARD':
            demo_ref = "Card payment simulation"
            payment_status_text = 'Completed'
        else:
            payment_method = 'COD'
            demo_ref = "Cash on Delivery (Pay at Doorstep)"
            payment_status_text = 'Pending (COD)'

        # 1. Create Demo Payment model instance
        Payment.objects.create(
            order=order,
            payment_method=payment_method,
            amount=order.total_amount,
            transaction_id=f"TXN-FS-{uuid.uuid4().hex[:8].upper()}",
            status='Success' if payment_method in ['UPI', 'CARD'] else 'Pending (COD)',
            demo_reference=demo_ref,
        )

        # 2. Update Order
        order.payment_method = payment_method
        order.payment_status = payment_status_text
        order.payment_reference = order.payment.transaction_id
        order.order_status = 'Order Placed'
        order.save()

        # 3. Deduct stock inventory and record StockHistory
        for item in order.items.all():
            prod = item.product
            prod.stock_quantity = max(0, prod.stock_quantity - item.quantity)
            prod.save()
            StockHistory.objects.create(
                product=prod,
                order=order,
                change_type='Order Placed',
                quantity_changed=-item.quantity,
                remaining_stock=prod.stock_quantity
            )

        # 4. Clear shopping cart from session
        request.session['cart'] = {}
        request.session.modified = True

        messages.success(request, "Payment successful! Your refrigerator order is confirmed.")
        return redirect('core:order_confirmation', order_id=order.order_id)

    qr_payload = (
        f"FridgeSmart order reference\n"
        f"Order ID: {order.order_id}\n"
        f"Total: INR {order.total_amount:.2f}\n"
        "Reference only; no bank payment is requested."
    )
    qr_image = qrcode.make(qr_payload)
    qr_buffer = BytesIO()
    qr_image.save(qr_buffer, format='PNG')

    context = {
        'order': order,
        'qr_code_data_uri': f"data:image/png;base64,{base64.b64encode(qr_buffer.getvalue()).decode('ascii')}",
    }
    return render(request, 'payment.html', context)


@login_required
def order_confirmation_view(request, order_id):
    """
    Renders clean Order Placed Successfully confirmation screen.
    Displays Order ID, Products, Quantity, Total Amount, Payment Status, and Date.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    context = {
        'order': order,
    }
    return render(request, 'order_confirmation.html', context)
