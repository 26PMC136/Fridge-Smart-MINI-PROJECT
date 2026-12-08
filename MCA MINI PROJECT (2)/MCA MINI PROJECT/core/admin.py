"""
FridgeSmart - Django Administration Dashboard & Back-Office

Configures Django's administrative back-office interface for store operations:
- Customer Management: User inline profiles, contact information, and account details.
- Catalog & Inventory: Brands, Categories, Products with live image previews and stock status badges.
- Order & Transactions: Orders with line-items, payments, and delivery statuses.
- Inventory Movement: Stock history tracking for auditing restocks and sales deductions.
- Warranty & Support: Warranty proxy models, service requests, and customer care tickets.
"""

from django.contrib import admin, messages
from django.shortcuts import redirect
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from django.utils.html import format_html, mark_safe
import datetime

from .models import (
    Brand, Category, Product, ProductImage,
    UserProfile, Wishlist,
    Order, OrderItem, Payment, StockHistory,
    SupportTicket, WarrantyRecord, WarrantyServiceRequest
)

# Custom Admin Branding
admin.site.site_header = "FridgeSmart Administration"
admin.site.site_title = "FridgeSmart Admin Portal"
admin.site.index_title = "FridgeSmart Operations & E-Commerce Management"


# ==============================================================================
# 1. CUSTOMER MANAGEMENT
# ==============================================================================

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Customer Profile & Shipping Address'
    fk_name = 'user'


class CustomerUserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'customer_phone',
        'customer_city',
        'is_staff',
        'is_active',
        'date_joined'
    )
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'profile__phone', 'profile__city')

    def customer_phone(self, obj):
        return obj.profile.phone if hasattr(obj, 'profile') and obj.profile.phone else '-'
    customer_phone.short_description = 'Phone'

    def customer_city(self, obj):
        return obj.profile.city if hasattr(obj, 'profile') and obj.profile.city else '-'
    customer_city.short_description = 'City'


admin.site.unregister(User)
admin.site.register(User, CustomerUserAdmin)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'city', 'state', 'pincode')
    search_fields = ('user__username', 'user__email', 'phone', 'city', 'pincode')


# ==============================================================================
# 2. PRODUCT & INVENTORY MANAGEMENT
# ==============================================================================

class StockLevelFilter(admin.SimpleListFilter):
    title = 'Inventory Status'
    parameter_name = 'stock_level'

    def lookups(self, request, model_admin):
        return (
            ('in_stock', 'In Stock (> 5 units)'),
            ('low_stock', 'Low Stock (1 - 5 units)'),
            ('out_of_stock', 'Out of Stock (0 units)'),
        )

    def queryset(self, request, queryset):
        if self.value() == 'in_stock':
            return queryset.filter(stock_quantity__gt=5)
        if self.value() == 'low_stock':
            return queryset.filter(stock_quantity__gte=1, stock_quantity__lte=5)
        if self.value() == 'out_of_stock':
            return queryset.filter(stock_quantity=0)
        return queryset


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    ordering = ('name',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    ordering = ('name',)


class ProductImageInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        primary = self.instance.image
        primary_exists = bool(primary)
        if primary_exists and getattr(primary, '_committed', True):
            primary_exists = primary.storage.exists(primary.name)
        photo_count = int(primary_exists)
        added_gallery_count = 0

        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get('DELETE'):
                continue

            image = form.cleaned_data.get('image')
            if not image:
                continue
            if getattr(image, '_committed', True):
                if not image.storage.exists(image.name):
                    continue
            photo_count += 1
            if form.instance._state.adding:
                added_gallery_count += 1

        initial_primary_exists = getattr(
            self, 'initial_primary_image_exists', primary_exists
        )
        added_primary_count = int(primary_exists and not initial_primary_exists)
        if photo_count > Product.MAX_PHOTOS and added_gallery_count + added_primary_count:
            raise ValidationError(
                f"A refrigerator can have no more than {Product.MAX_PHOTOS} photos, including its primary photo."
            )


class ProductImageInline(admin.StackedInline):
    model = ProductImage
    formset = ProductImageInlineFormSet
    extra = 0
    max_num = Product.MAX_PHOTOS
    can_delete = True
    # Stacked layout keeps the FileField's "Currently / Clear" controls,
    # caption and preview on separate lines so labels and inputs no longer
    # overlap or get truncated the way the dense tabular layout does.
    fields = ('display_order', 'image_type', 'image', 'caption', 'gallery_thumb')
    readonly_fields = ('gallery_thumb',)

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        formset.initial_primary_image_exists = bool(obj and obj.has_primary_image)
        return formset

    def gallery_thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 50px; height: 50px; object-fit: contain; border-radius: 4px; border: 1px solid #cbd5e1;" />',
                obj.image.url
            )
        return mark_safe('<span style="color: #94a3b8; font-size: 0.8rem;">No image</span>')
    gallery_thumb.short_description = 'Preview'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = [ProductImageInline]
    list_display = (
        'image_preview',
        'name',
        'brand',
        'category',
        'price',
        'capacity_litres',
        'energy_rating',
        'stock_quantity',
        'stock_badge',
        'is_active',
    )
    readonly_fields = ('image_preview',)
    list_filter = (
        StockLevelFilter,
        'brand',
        'category',
        'energy_rating',
        'number_of_doors',
        'is_active',
    )
    search_fields = (
        'name',
        'model_number',
        'brand__name',
        'category__name',
        'cooling_technology',
    )
    list_editable = ('price', 'stock_quantity', 'is_active')

    def has_delete_permission(self, request, obj=None):
        return False

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'brand', 'category', 'model_number', 'description')
        }),
        ('Pricing & Inventory', {
            'fields': ('price', 'original_price', 'discount', 'stock_quantity')
        }),
        ('Refrigerator Specifications', {
            'fields': ('capacity_litres', 'energy_rating', 'number_of_doors', 'cooling_technology', 'color')
        }),
        ('Dimensions (for Space Fit Checker)', {
            'fields': ('width_cm', 'height_cm', 'depth_cm'),
            'description': 'Precise measurements in centimeters.'
        }),
        ('Energy & Warranty', {
            'fields': ('annual_energy_consumption', 'product_warranty', 'compressor_warranty'),
            'description': 'Annual energy consumption in kWh/year.'
        }),
        ('Media & Status', {
            'fields': ('image', 'image_preview', 'is_active')
        }),
    )

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" style="width: 48px; height: 48px; object-fit: contain; border-radius: 4px; border: 1px solid #cbd5e1;" />',
                obj.image.url
            )
        return mark_safe('<span style="color: #94a3b8; font-size: 0.8rem;">No image</span>')
    image_preview.short_description = 'Thumbnail'

    def stock_badge(self, obj):
        if not obj:
            return mark_safe('<span style="color: #94a3b8; font-size: 0.8rem;">New</span>')
        if obj.stock_quantity == 0:
            return mark_safe('<span style="background-color: #fee2e2; color: #b91c1c; font-weight: 700; padding: 2px 8px; border-radius: 9999px; font-size: 0.75rem;">Out of Stock</span>')
        elif obj.stock_quantity <= 5:
            return format_html('<span style="background-color: #fef3c7; color: #b45309; font-weight: 700; padding: 2px 8px; border-radius: 9999px; font-size: 0.75rem;">Low Stock ({} left)</span>', obj.stock_quantity)
        return mark_safe('<span style="background-color: #dcfce7; color: #15803d; font-weight: 700; padding: 2px 8px; border-radius: 9999px; font-size: 0.75rem;">In Stock</span>')
    stock_badge.short_description = 'Inventory Status'

    def response_change(self, request, obj):
        """After product is edited, route directly back to the Products & Inventory operations hub."""
        if "_continue" in request.POST:
            return super().response_change(request, obj)
        messages.success(request, f"Refrigerator '{obj.brand.name} {obj.name}' (#{obj.model_number}) updated successfully.")
        return redirect('admin_products')

    def response_add(self, request, obj, post_url_continue=None):
        """After adding a refrigerator, route directly back to the Products & Inventory hub."""
        if "_continue" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        messages.success(request, f"Refrigerator '{obj.brand.name} {obj.name}' (#{obj.model_number}) created successfully.")
        return redirect('admin_products')

    def response_delete(self, request, obj_display, obj_id):
        """After deleting a product, return to Products & Inventory."""
        messages.info(request, f"Product '{obj_display}' deleted.")
        return redirect('admin_products')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ('product', 'image_type', 'display_order', 'gallery_thumb', 'created_at')
    list_filter = ('image_type', 'product__brand')
    search_fields = ('product__name', 'product__model_number', 'caption')
    ordering = ('product', 'display_order')

    def gallery_thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 44px; height: 44px; object-fit: contain; border-radius: 4px; border: 1px solid #cbd5e1;" />',
                obj.image.url
            )
        return mark_safe('<span style="color: #94a3b8; font-size: 0.8rem;">No file</span>')
    gallery_thumb.short_description = 'Thumbnail'


@admin.register(StockHistory)
class StockHistoryAdmin(admin.ModelAdmin):
    list_display = ('product', 'change_type', 'quantity_changed', 'remaining_stock', 'order', 'timestamp')
    list_filter = ('change_type', 'timestamp')
    search_fields = ('product__name', 'order__order_id')
    readonly_fields = ('product', 'order', 'change_type', 'quantity_changed', 'remaining_stock', 'timestamp')


# ==============================================================================
# 3. ORDER MANAGEMENT
# ==============================================================================

class PaymentInline(admin.StackedInline):
    model = Payment
    extra = 0
    readonly_fields = ('transaction_id', 'payment_method', 'amount', 'status', 'demo_reference', 'created_at')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'price', 'quantity', 'total_price')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_id',
        'customer_account',
        'phone',
        'formatted_total',
        'payment_method',
        'payment_status',
        'order_status',
        'created_at',
    )
    list_filter = ('order_status', 'payment_method', 'payment_status', 'created_at')
    search_fields = ('order_id', 'full_name', 'user__username', 'user__email', 'phone', 'email', 'city')
    list_editable = ('order_status', 'payment_status')
    inlines = [OrderItemInline, PaymentInline]
    ordering = ('-created_at',)

    def customer_account(self, obj):
        if obj.user:
            return format_html('<strong>{}</strong><br><small style="color: #64748b;">{}</small>', obj.user.username, obj.full_name)
        return format_html('Guest: {}', obj.full_name)
    customer_account.short_description = 'Customer'

    def formatted_total(self, obj):
        return f"₹{obj.total_amount:,.0f}"
    formatted_total.short_description = 'Total Amount'

    def response_change(self, request, obj):
        """After order is edited, route directly back to the Orders & Fulfillment desk."""
        if "_continue" in request.POST:
            return super().response_change(request, obj)
        messages.success(request, f"Order #{obj.order_id} updated successfully.")
        return redirect('admin_orders')

    def response_add(self, request, obj, post_url_continue=None):
        if "_continue" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        messages.success(request, f"Order #{obj.order_id} created successfully.")
        return redirect('admin_orders')

    def response_delete(self, request, obj_display, obj_id):
        messages.info(request, f"Order '{obj_display}' deleted.")
        return redirect('admin_orders')


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product', 'price', 'quantity', 'total_price')
    list_filter = ('product__brand', 'product__category')
    search_fields = ('order__order_id', 'product__name')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'order', 'payment_method', 'amount', 'status', 'created_at')
    list_filter = ('payment_method', 'status', 'created_at')
    search_fields = ('transaction_id', 'order__order_id', 'demo_reference')


# ==============================================================================
# 4. WARRANTY MANAGEMENT
# ==============================================================================

@admin.register(WarrantyRecord)
class WarrantyRecordAdmin(admin.ModelAdmin):
    list_display = (
        'get_order_id',
        'get_customer',
        'product',
        'get_purchase_date',
        'get_product_warranty',
        'get_compressor_warranty',
        'warranty_status',
    )
    search_fields = ('order__order_id', 'order__full_name', 'order__user__username', 'product__name')
    list_filter = ('product__brand', 'order__created_at')

    def get_order_id(self, obj):
        return obj.order.order_id
    get_order_id.short_description = 'Order ID'

    def get_customer(self, obj):
        if obj.order.user:
            return f"{obj.order.user.username} ({obj.order.full_name})"
        return obj.order.full_name
    get_customer.short_description = 'Customer'

    def get_purchase_date(self, obj):
        return obj.order.created_at.strftime("%d %b %Y")
    get_purchase_date.short_description = 'Purchase Date'

    def get_product_warranty(self, obj):
        return obj.product.product_warranty
    get_product_warranty.short_description = 'Comprehensive'

    def get_compressor_warranty(self, obj):
        return obj.product.compressor_warranty
    get_compressor_warranty.short_description = 'Compressor'

    def warranty_status(self, obj):
        now = datetime.date.today()
        purchase_date = obj.order.created_at.date()
        expiry = purchase_date + datetime.timedelta(days=365)
        if now <= expiry:
            days = (expiry - now).days
            return format_html('<span style="color: #15803d; font-weight: 700;">Active ({} days left)</span>', days)
        return mark_safe('<span style="color: #b91c1c; font-weight: 600;">Expired</span>')
    warranty_status.short_description = 'Warranty Status'

    def has_add_permission(self, request):
        return False


@admin.register(WarrantyServiceRequest)
class WarrantyServiceRequestAdmin(admin.ModelAdmin):
    list_display = ('ticket_id', 'user', 'product', 'order', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('ticket_id', 'user__username', 'subject', 'description')
    list_editable = ('status',)
    fieldsets = (
        ('Warranty Claim Information', {
            'fields': ('ticket_id', 'user', 'product', 'order', 'subject', 'description')
        }),
        ('Technician / Service Action', {
            'fields': ('status', 'admin_response')
        }),
    )
    readonly_fields = ('ticket_id', 'user', 'created_at')

    def get_queryset(self, request):
        return super().get_queryset(request).filter(issue_type='warranty')

    def response_change(self, request, obj):
        """After warranty claim is updated, route back to Warranty desk."""
        if "_continue" in request.POST:
            return super().response_change(request, obj)
        messages.success(request, f"Warranty request #{obj.ticket_id} updated successfully.")
        return redirect('admin_warranty')

    def response_add(self, request, obj, post_url_continue=None):
        if "_continue" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        messages.success(request, f"Warranty request #{obj.ticket_id} created successfully.")
        return redirect('admin_warranty')

    def response_delete(self, request, obj_display, obj_id):
        messages.info(request, f"Warranty request '{obj_display}' deleted.")
        return redirect('admin_warranty')


# ==============================================================================
# 5. CUSTOMER CARE & WISHLIST
# ==============================================================================

@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ('ticket_id', 'user', 'issue_type', 'subject', 'ticket_status_badge', 'created_at')
    list_filter = ('status', 'issue_type', 'created_at')
    search_fields = ('ticket_id', 'user__username', 'subject', 'description')
    list_editable = ()
    fieldsets = (
        ('Ticket Information', {
            'fields': ('ticket_id', 'user', 'product', 'order', 'issue_type', 'subject', 'description')
        }),
        ('Support Team Resolution', {
            'fields': ('status', 'admin_response')
        }),
    )
    readonly_fields = ('ticket_id', 'user', 'created_at', 'updated_at')

    def ticket_status_badge(self, obj):
        colors = {
            'Open': '#b45309',
            'In Progress': '#0284c7',
            'Resolved': '#15803d',
            'Closed': '#64748b',
        }
        color = colors.get(obj.status, '#334155')
        return format_html('<span style="color: {}; font-weight: 700;">{}</span>', color, obj.status)
    ticket_status_badge.short_description = 'Status'

    def response_change(self, request, obj):
        """After support ticket is updated, route back to Support Tickets Desk."""
        if "_continue" in request.POST:
            return super().response_change(request, obj)
        messages.success(request, f"Ticket #{obj.ticket_id} updated successfully.")
        return redirect('admin_tickets')

    def response_add(self, request, obj, post_url_continue=None):
        if "_continue" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        messages.success(request, f"Ticket #{obj.ticket_id} created successfully.")
        return redirect('admin_tickets')

    def response_delete(self, request, obj_display, obj_id):
        messages.info(request, f"Ticket '{obj_display}' deleted.")
        return redirect('admin_tickets')


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'created_at')
    search_fields = ('user__username', 'product__name')
