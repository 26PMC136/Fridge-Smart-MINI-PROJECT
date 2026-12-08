"""
FridgeSmart - Core Data Models Architecture

This module defines the database models for the FridgeSmart E-Commerce web application:
- Brand: Refrigerator manufacturing brands (LG, Samsung, Whirlpool, Bosch, Haier, Godrej).
- Category: Refrigerator categories (Single Door, Double Door, Side-by-Side, etc.).
- Product: Detailed technical specifications, pricing, energy ratings, and inventory.
- ProductImage: Ordered refrigerator gallery photos, with a four-photo storefront limit.
- UserProfile: Customer address and phone extension for Django's built-in User.
- Wishlist: Customer saved items.
- Order & OrderItem: Checkout order tracking, delivery info, and purchased items.
- Payment: Simulated payment transaction records.
- StockHistory: Inventory audit trail for stock movements.
- SupportTicket: Customer service and warranty claims.
- WarrantyRecord & WarrantyServiceRequest: Proxy models for administrative warranty workflows.
"""

import hashlib
import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils.functional import cached_property


class Brand(models.Model):
    """
    Brand model representing refrigerator manufacturers
    (e.g., LG, Samsung, Whirlpool, Haier, Godrej, Bosch).
    """
    name = models.CharField(max_length=100, unique=True, help_text="Brand name (e.g. LG, Samsung)")
    description = models.TextField(blank=True, help_text="Short description or tagline of the brand")
    logo = models.ImageField(upload_to='brands/', blank=True, null=True, help_text="Brand logo image")
    is_active = models.BooleanField(default=True, help_text="Designates whether this brand is displayed in the catalog")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Brand'
        verbose_name_plural = 'Brands'

    def __str__(self):
        return self.name


class Category(models.Model):
    """
    Category model representing refrigerator types
    (e.g., Single Door, Double Door, Side-by-Side, French Door, Mini Refrigerator).
    """
    name = models.CharField(max_length=100, unique=True, help_text="Category name (e.g. Double Door, Side-by-Side)")
    description = models.TextField(blank=True, help_text="Description of this refrigerator category")
    is_active = models.BooleanField(default=True, help_text="Designates whether this category is active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    """
    Product model representing a refrigerator with comprehensive specifications,
    dimensions, energy ratings, warranty, and inventory.
    """
    ENERGY_STAR_CHOICES = [
        (1, '1 Star'),
        (2, '2 Star'),
        (3, '3 Star'),
        (4, '4 Star'),
        (5, '5 Star'),
    ]
    MAX_PHOTOS = 4

    DOOR_CHOICES = [
        (1, '1 Door (Single Door)'),
        (2, '2 Doors (Double Door)'),
        (3, '3 Doors (Triple Door)'),
        (4, '4 Doors (French Door)'),
        (5, 'Side-by-Side Multi-Door'),
    ]

    # Basic Information
    name = models.CharField(max_length=200, help_text="Full product name (e.g. 340L Frost-Free Double Door Refrigerator)")
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    model_number = models.CharField(max_length=100, unique=True, help_text="Unique model number (e.g. GL-T382VPZX)")
    description = models.TextField(blank=True, help_text="Detailed description of features, cooling system, and benefits")

    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Selling price in ₹")
    original_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Original price / MRP in ₹")
    discount = models.PositiveIntegerField(default=0, blank=True, help_text="Discount percentage (e.g. 15 for 15% off)")

    # Refrigerator Specifications
    capacity_litres = models.PositiveIntegerField(help_text="Storage capacity in Litres (e.g. 340)")
    energy_rating = models.PositiveSmallIntegerField(choices=ENERGY_STAR_CHOICES, default=3, help_text="BEE Star Rating (1 to 5 Stars)")
    number_of_doors = models.PositiveSmallIntegerField(choices=DOOR_CHOICES, default=2, help_text="Number of doors")
    cooling_technology = models.CharField(max_length=150, blank=True, help_text="e.g. Inverter Linear Cooling, Multi Air Flow, Direct Cool")
    color = models.CharField(max_length=80, blank=True, help_text="Exterior finish/color (e.g. Shiny Steel, Dazzle Steel, Black Glass)")

    # Dimensions (Required for Kitchen Space Checker)
    width_cm = models.DecimalField(max_digits=6, decimal_places=2, default=60.00, blank=True, help_text="Width in cm (e.g. 60.00)")
    height_cm = models.DecimalField(max_digits=6, decimal_places=2, default=168.00, blank=True, help_text="Height in cm (e.g. 168.00)")
    depth_cm = models.DecimalField(max_digits=6, decimal_places=2, default=68.00, blank=True, help_text="Depth in cm (e.g. 68.00)")

    # Warranty
    product_warranty = models.CharField(max_length=100, default="1 Year Comprehensive", blank=True, help_text="e.g. 1 Year Comprehensive")
    compressor_warranty = models.CharField(max_length=100, default="10 Years on Compressor", blank=True, help_text="e.g. 10 Years on Inverter Compressor")

    # Energy Information (Required for Electricity Cost Estimator)
    annual_energy_consumption = models.PositiveIntegerField(default=210, blank=True, help_text="Estimated annual power consumption in kWh (units/year)")

    # Inventory / Stock Management
    stock_quantity = models.PositiveIntegerField(default=10, blank=True, help_text="Number of units currently in stock")

    # Product Image
    image = models.ImageField(upload_to='products/', blank=True, null=True, help_text="Primary product photograph")

    # Status / Timestamps
    is_active = models.BooleanField(default=True, help_text="Active products are visible to customers")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Product'
        verbose_name_plural = 'Products'

    def __str__(self):
        return f"{self.brand.name} {self.name} ({self.capacity_litres}L)"

    @property
    def is_in_stock(self):
        """Returns True if stock quantity is greater than 0."""
        return self.stock_quantity > 0

    @property
    def stock_status(self):
        """Returns customer-friendly stock availability string."""
        if self.stock_quantity == 0:
            return "Out of Stock"
        elif self.stock_quantity <= 5:
            return "Low Stock"
        return "In Stock"

    def save(self, *args, **kwargs):
        """Auto-calculates discount percentage if original_price is provided."""
        if self.original_price and self.original_price > self.price:
            calc_discount = round(((self.original_price - self.price) / self.original_price) * 100)
            if self.discount == 0:
                self.discount = calc_discount
        super().save(*args, **kwargs)

    @property
    def main_image(self):
        """Primary photograph of the refrigerator."""
        return self.image

    @property
    def has_primary_image(self):
        return bool(self.image and self.image.storage.exists(self.image.name))

    @cached_property
    def _unique_product_photos(self):
        photos = []
        seen_hashes = set()
        candidates = []
        primary_exists = self.has_primary_image

        if primary_exists:
            candidates.append(('front', self.image, None))

        for gallery_image in self.gallery_images.all():
            if not gallery_image.file_exists:
                continue
            candidates.append((gallery_image.image_type, gallery_image.image, gallery_image.id))

        for image_type, image, gallery_image_id in candidates:
            digest = hashlib.sha256()
            with image.open('rb') as image_file:
                for chunk in iter(lambda: image_file.read(64 * 1024), b''):
                    digest.update(chunk)
            image_hash = digest.digest()
            if image_hash in seen_hashes:
                continue
            seen_hashes.add(image_hash)
            photos.append((image_type, image.url, gallery_image_id))

        return photos

    @property
    def gallery_views(self):
        """
        Returns only real product photos, with one fallback when none are uploaded.
        """
        from django.conf import settings

        view_specs = {
            'front': ('Front View', 'Doors Closed', 'Front view of the refrigerator.'),
            'doors_open': ('Doors Open', 'Interior View', 'Interior view of the refrigerator.'),
            'features': ('Features', 'Interior & Close-up', 'Product features and finish.'),
            'side': ('Side View', 'Side Profile', 'Side profile of the refrigerator.'),
            'back': ('Back View', 'Rear Panel', 'Rear view of the refrigerator.'),
            'specs': ('Specifications', 'Dimensions & Ratings', 'Product specifications.'),
        }
        photos = self._unique_product_photos
        if not photos:
            return [{
                'index': 1,
                'key': 'placeholder',
                'title': 'Product Photo',
                'subtitle': '',
                'label': 'Product Photo',
                'url': f"{settings.STATIC_URL}images/placeholder_refrigerator.jpg",
                'desc': 'Product photos are not available yet.',
                'is_uploaded': False,
            }]

        result = []
        for index, (key, url, gallery_image_id) in enumerate(photos[:self.MAX_PHOTOS], start=1):
            title, subtitle, desc = view_specs.get(
                key, ('Product Photo', 'Product View', 'Product photo.')
            )
            result.append({
                'index': index,
                'key': key,
                'title': title,
                'subtitle': subtitle,
                'label': f"{title} ({subtitle})" if subtitle else title,
                'url': url,
                'gallery_image_id': gallery_image_id,
                'desc': desc,
                'is_uploaded': True,
            })
        return result

    @property
    def is_new_arrival(self):
        """Designates if this model qualifies for the 'NEW ARRIVAL' badge."""
        return self.id in [1, 2, 4, 10, 11, 13, 17, 20]

    @property
    def rating_score(self):
        """Calculates a realistic customer satisfaction rating (out of 5)."""
        base_ratings = {5: 4.8, 4: 4.5, 3: 4.2, 2: 3.9, 1: 3.6}
        return base_ratings.get(self.energy_rating, 4.3)

    @property
    def ratings_count(self):
        """Realistic customer rating count."""
        return 1240 + ((self.id or 1) * 63)

    @property
    def reviews_count(self):
        """Realistic customer written review count."""
        return 148 + ((self.id or 1) * 11)

    @property
    def emi_amount(self):
        """Calculates estimated 12-month No-Cost EMI."""
        return round(float(self.price) / 12)

    @property
    def total_photos_count(self):
        """Count photo files that still exist in configured media storage."""
        return len(self._unique_product_photos)


class ProductImage(models.Model):
    """
    Ordered gallery photos for refrigerator products.
    """
    IMAGE_TYPE_CHOICES = [
        ('front', 'Front View — Doors Closed'),
        ('doors_open', 'Doors Open — Interior View'),
        ('features', 'Features — Interior & Close-up'),
        ('side', 'Side View — Side Profile'),
        ('back', 'Back View — Rear Panel'),
        ('specs', 'Specifications — Dimensions & Ratings'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='products/gallery/', blank=True, null=True, help_text="Refrigerator gallery photograph")
    image_type = models.CharField(max_length=20, choices=IMAGE_TYPE_CHOICES, default='front', blank=True)
    display_order = models.PositiveSmallIntegerField(default=1, blank=True)
    caption = models.CharField(max_length=200, blank=True, help_text="Optional view caption or feature detail")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', 'id']
        verbose_name = 'Product Image'
        verbose_name_plural = 'Product Images'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    @property
    def file_exists(self):
        return bool(self.image and self.image.storage.exists(self.image.name))

    def __str__(self):
        return f"{self.product.name} - {self.get_image_type_display()} (#{self.display_order})"



class UserProfile(models.Model):
    """
    Extends Django's standard User with shipping address and phone number.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=15, blank=True)

    class Meta:
        verbose_name = 'Customer Profile'
        verbose_name_plural = 'Customer Profiles'

    def __str__(self):
        return f"Profile of {self.user.username}"


class Wishlist(models.Model):
    """
    User's saved refrigerator models.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"


class Order(models.Model):
    """
    Customer order containing shipping info, order status, and demo payment reference.
    """
    STATUS_CHOICES = [
        ('Order Placed', 'Order Placed'),
        ('Confirmed', 'Confirmed'),
        ('Packed', 'Packed'),
        ('Shipped', 'Shipped'),
        ('Out for Delivery', 'Out for Delivery'),
        ('Delivered', 'Delivered'),
        ('Cancelled', 'Cancelled'),
    ]

    PAYMENT_METHODS = [
        ('COD', 'Cash on Delivery'),
        ('UPI', 'UPI'),
        ('CARD', 'Credit / Debit Card'),
        ('NETBANKING', 'Net Banking'),
    ]

    PAYMENT_STATUS = [
        ('Pending', 'Pending'),
        ('Completed', 'Completed'),
        ('Failed', 'Failed'),
    ]

    order_id = models.CharField(max_length=30, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    
    # Shipping & contact details
    full_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=15)

    # Financials
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    delivery_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    # Payment details (Simulated / Demo)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='COD')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='Completed')
    payment_reference = models.CharField(max_length=60, blank=True, help_text="Demo simulated reference ID")

    # Order lifecycle
    order_status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Order Placed')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.order_id} - {self.full_name} ({self.order_status})"

    def save(self, *args, **kwargs):
        if not self.order_id:
            # Generate beginner-friendly clean order ID e.g. FS-2026-XXXX
            self.order_id = f"FS-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)


class OrderItem(models.Model):
    """
    Individual refrigerator items within an order.
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name='order_items')
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price per unit at purchase")
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        prod_name = self.product.name if self.product else "Deleted Product"
        return f"{self.quantity}x {prod_name} in Order #{self.order.order_id}"

    @property
    def total_price(self):
        if self.price is not None and self.quantity is not None:
            return self.price * self.quantity
        return 0


class Payment(models.Model):
    """
    Demo payment transaction record linked to an Order.
    """
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    payment_method = models.CharField(max_length=30, choices=Order.PAYMENT_METHODS, default='COD')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_id = models.CharField(max_length=60, unique=True)
    status = models.CharField(max_length=30, default='Success')
    demo_reference = models.CharField(max_length=100, blank=True, help_text="Masked card or UPI ID")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Payment'
        verbose_name_plural = 'Payments'

    def __str__(self):
        return f"Payment #{self.transaction_id} for Order #{self.order.order_id} - ₹{self.amount} ({self.status})"


class StockHistory(models.Model):
    """
    Inventory movement log tracking sales and stock updates.
    """
    CHANGE_TYPES = [
        ('Order Placed', 'Order Placed'),
        ('Manual Adjustment', 'Manual Adjustment'),
        ('Order Cancelled', 'Order Cancelled Restock'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_history')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    change_type = models.CharField(max_length=50, choices=CHANGE_TYPES)
    quantity_changed = models.IntegerField(help_text="Negative for sales, positive for restocks")
    remaining_stock = models.PositiveIntegerField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Stock History'
        verbose_name_plural = 'Stock Histories'

    def __str__(self):
        return f"{self.product.name}: {self.quantity_changed} ({self.change_type})"


class SupportTicket(models.Model):
    """
    Refrigerator-specific customer support tickets.
    """
    ISSUE_CHOICES = [
        ('not_cooling', 'Refrigerator Not Cooling'),
        ('noise', 'Excessive Compressor Noise'),
        ('ice_formation', 'Excessive Ice Formation / Defrost Failure'),
        ('leakage', 'Water Leakage Inside or Outside'),
        ('door_seal', 'Door Not Closing / Gasket Damaged'),
        ('compressor', 'Compressor Not Starting / Tripping'),
        ('warranty', 'Warranty & Registration Support'),
        ('delivery_damage', 'Delivery Transit Damage'),
        ('payment', 'Demo Payment & Invoice Query'),
        ('other', 'General Refrigerator Inquiry'),
    ]

    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    ]

    WARRANTY_DECISION_CHOICES = [
        ('Pending', 'Pending Review'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    ticket_id = models.CharField(max_length=30, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    issue_type = models.CharField(max_length=40, choices=ISSUE_CHOICES)
    subject = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Open')
    warranty_decision = models.CharField(
        max_length=12,
        choices=WARRANTY_DECISION_CHOICES,
        default='Pending',
        help_text="Claim decision for warranty service requests.",
    )
    admin_response = models.TextField(blank=True, help_text="FridgeSmart support resolution or technician assignment")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Support Ticket'
        verbose_name_plural = 'Support Tickets'

    def __str__(self):
        return f"Ticket #{self.ticket_id} - {self.subject} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.ticket_id:
            self.ticket_id = f"TCK-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)


class WarrantyRecord(OrderItem):
    """
    Proxy model representing customer refrigerator warranty records in Django Admin.
    """
    class Meta:
        proxy = True
        verbose_name = 'Warranty Record'
        verbose_name_plural = 'Warranty Records'


class WarrantyServiceRequest(SupportTicket):
    """
    Proxy model representing warranty and service repair tickets in Django Admin.
    """
    class Meta:
        proxy = True
        verbose_name = 'Warranty Service Request'
        verbose_name_plural = 'Warranty Service Requests'
