"""
FridgeSmart - Automated Test Suite

Covers end-to-end functionality verification:
- Access control & unauthenticated redirects
- Customer registration & login (via username and email)
- Homepage, Brands, and Refrigerator Catalog filtering
- Product details and multi-image gallery view properties
- Permission boundaries (Customer vs Staff Django Admin access)
"""

from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from decimal import Decimal
from io import BytesIO
import base64
import re
import tempfile

from core.forms import UserRegistrationForm
from core.models import Product, Brand, Category, UserProfile, Wishlist, Order, OrderItem


def uploaded_test_image(name):
    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile

    buffer = BytesIO()
    seed = sum(name.encode())
    color = (seed % 256, len(name) % 256, (seed * 3) % 256)
    Image.new('RGB', (1, 1), color=color).save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


class FridgeSmartTestCase(TestCase):
    def setUp(self):
        media_directory = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=media_directory.name)
        media_settings.enable()
        self.addCleanup(media_directory.cleanup)
        self.addCleanup(media_settings.disable)

        self.client = Client()

        # Create brand & category
        self.brand_lg = Brand.objects.create(name='LG', description='Life\'s Good with Smart Inverter Cooling')
        self.brand_samsung = Brand.objects.create(name='Samsung', description='Intelligent SpaceMax cooling')
        self.cat_double = Category.objects.create(name='Double Door', description='Frost-free double door')
        self.cat_single = Category.objects.create(name='Single Door', description='Direct cool single door')

        # Create 2 test products
        self.p1 = Product.objects.create(
            name='340L Smart Inverter Double Door',
            brand=self.brand_lg,
            category=self.cat_double,
            model_number='TEST-LG-340',
            description='Test LG 340L Inverter refrigerator.',
            price=Decimal('38990.00'),
            original_price=Decimal('46990.00'),
            discount=17,
            capacity_litres=340,
            energy_rating=4,
            number_of_doors=2,
            cooling_technology='Smart Inverter Linear',
            color='Shiny Steel',
            width_cm=Decimal('60.00'),
            height_cm=Decimal('168.00'),
            depth_cm=Decimal('68.00'),
            product_warranty='1 Year Comprehensive',
            compressor_warranty='10 Years Compressor',
            annual_energy_consumption=210,
            stock_quantity=10,
            is_active=True
        )

        # Create customer user
        self.customer = User.objects.create_user(
            username='testcustomer',
            email='customer@example.com',
            password='Password123!',
            first_name='Test',
            last_name='Customer'
        )
        UserProfile.objects.create(user=self.customer)

        # Create admin staff user
        self.admin_user = User.objects.create_superuser(
            username='testadmin',
            email='admin@fridgesmart.com',
            password='AdminPassword123!'
        )

    def test_01_unauthenticated_can_access_home(self):
        """Unauthenticated visitor to '/' must land directly on home page without login redirect."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Smart Cooling')

    def test_02_login_page_renders_with_branding(self):
        """Login page must display FridgeSmart name and tagline."""
        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Fridge')
        self.assertContains(response, 'Smart Cooling. Smarter Choice.')
        self.assertContains(response, 'data-password-toggle="id_password"')
        self.assertNotContains(response, 'password-help-text')
        self.assertNotContains(response, 'New accounts: 8+ characters')
        self.assertContains(response, 'data-eye-closed hidden')
        self.assertContains(response, 'main.js?v=20261023-password-toggle')

    def test_03_customer_registration(self):
        """New customer can register successfully and gets redirected to login."""
        registration_page = self.client.get('/register/')
        self.assertContains(registration_page, 'class="password-toggle"', count=2)
        self.assertNotContains(registration_page, 'password-requirements')
        self.assertNotContains(registration_page, 'At least 8 characters')
        self.assertNotContains(registration_page, 'One lowercase letter')
        self.assertNotContains(registration_page, 'One number')
        self.assertNotContains(registration_page, 'One symbol')
        self.assertContains(registration_page, 'password-help-text')
        self.assertContains(registration_page, 'New accounts: 8+ characters with a lowercase letter, number, and symbol.')
        self.assertContains(registration_page, 'Uppercase letters are allowed; passwords are case-sensitive.')
        self.assertContains(registration_page, 'data-password-toggle="id_password"', count=1)
        self.assertContains(registration_page, 'data-password-toggle="id_confirm_password"', count=1)
        self.assertContains(registration_page, 'data-eye-closed hidden', count=2)
        self.assertContains(registration_page, 'style.css?v=20261126-catalog-filter-results')
        self.assertContains(registration_page, 'main.js?v=20261023-password-toggle')

        response = self.client.post('/register/', {
            'first_name': 'New',
            'last_name': 'Shopper',
            'username': 'newshopper',
            'email': 'newshopper@example.com',
            'password': 'SecurePass123!',
            'confirm_password': 'SecurePass123!',
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)
        self.assertTrue(User.objects.filter(username='newshopper').exists())

    def test_registration_rejects_password_missing_required_character_types(self):
        """Registration password must include lowercase, number, and symbol."""
        password = 'Password123'
        form = UserRegistrationForm(data={
            'first_name': 'New',
            'username': 'passwordrules',
            'email': 'passwordrules@example.com',
            'password': password,
            'confirm_password': password,
        })

        self.assertFalse(form.is_valid())
        self.assertIn('password', form.errors)

    def test_registration_password_requires_at_least_eight_characters(self):
        """Registration password must satisfy the minimum length requirement."""
        password = 'a1!bcde'
        form = UserRegistrationForm(data={
            'first_name': 'New',
            'username': 'shortpassword',
            'email': 'shortpassword@example.com',
            'password': password,
            'confirm_password': password,
        })

        self.assertFalse(form.is_valid())
        self.assertIn('password', form.errors)

    def test_registration_password_accepts_all_required_character_types(self):
        """A password with sufficient length and required character types is accepted."""
        password = 'securepass1!'
        form = UserRegistrationForm(data={
            'first_name': 'New',
            'username': 'validpassword',
            'email': 'validpassword@example.com',
            'password': password,
            'confirm_password': password,
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_04_customer_login_with_username(self):
        """Customer can sign in using their username."""
        response = self.client.post('/login/', {
            'username': 'testcustomer',
            'password': 'Password123!',
        })
        self.assertEqual(response.status_code, 302)
        # Should redirect to home '/'
        self.assertIn(response.url, ['/', '/home/'])

    def test_05_customer_login_with_email(self):
        """Customer can sign in using their email address."""
        response = self.client.post('/login/', {
            'username': 'customer@example.com',
            'password': 'Password123!',
        })
        self.assertEqual(response.status_code, 302)

    def test_06_home_page_authenticated(self):
        """Authenticated customer can access home page with brand cards & featured items."""
        self.client.force_login(self.customer)
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Smart Cooling')
        self.assertContains(response, 'Featured Refrigerators')

    def test_07_brands_page(self):
        """Brands page lists active brands and filters by brand."""
        self.client.force_login(self.customer)
        response = self.client.get('/brands/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'LG')

        response_lg = self.client.get('/brands/?brand=LG')
        self.assertEqual(response_lg.status_code, 200)
        self.assertContains(response_lg, 'LG Refrigerators')

    def test_08_refrigerator_catalog(self):
        """Catalog page displays products and supports search and filtering."""
        self.client.force_login(self.customer)
        response = self.client.get('/refrigerators/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Explore Refrigerators')
        self.assertContains(response, 'action="/refrigerators/#catalogResults"')
        self.assertContains(response, 'id="catalogResults"')

        # Search test
        response_search = self.client.get('/refrigerators/?q=Inverter')
        self.assertEqual(response_search.status_code, 200)
        self.assertContains(response_search, '340L')

        response_filtered = self.client.get('/refrigerators/', {'ec_price': '30000-40000'})
        self.assertEqual(response_filtered.status_code, 200)
        self.assertEqual(list(response_filtered.context['products']), [self.p1])
        self.assertContains(response_filtered, 'Price: ₹30000 – ₹40000')
        self.assertEqual(response_filtered.context['custom_price_min'], '30000')
        self.assertEqual(response_filtered.context['custom_price_max'], '40000')

    def test_catalog_search_matches_brand_model_and_capacity(self):
        self.client.force_login(self.customer)

        for query in ('LG', 'TEST-LG-340', 'TESTLG340', 'TEST LG 340', '340'):
            with self.subTest(query=query):
                response = self.client.get('/refrigerators/', {'q': query})
                self.assertEqual(response.status_code, 200)
                self.assertIn(self.p1, response.context['products'])

    def test_catalog_search_requires_all_words_to_match_a_product(self):
        self.client.force_login(self.customer)
        response = self.client.get('/refrigerators/', {'q': 'LG TESTLG340'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['products']), [self.p1])

    def test_09_product_details_and_image_gallery(self):
        """Product details page loads a four-view gallery and has no 360 features."""
        from core.models import ProductImage

        self.p1.image = uploaded_test_image('gallery-primary.png')
        self.p1.save()
        for index, image_type in enumerate(['doors_open', 'features', 'side'], start=1):
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image(f'gallery-view-{index}.png'),
                image_type=image_type,
                display_order=index,
            )
        self.client.force_login(self.customer)
        response = self.client.get(f'/refrigerators/{self.p1.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Front View')
        self.assertContains(response, 'Doors Open')
        self.assertContains(response, 'Features')
        self.assertContains(response, 'Side View')
        self.assertContains(response, 'id="galleryZoomLens"')
        self.assertContains(response, 'id="galleryZoomResult"')
        self.assertContains(response, '1 / 4')
        self.assertContains(response, 'Special Price')
        self.assertContains(response, 'Available Offers')
        self.assertContains(response, 'Technical Specifications')
        self.assertContains(response, 'Warranty')
        self.assertNotContains(response, '360°')
        self.assertNotContains(response, '360-degree')

    def test_10_gallery_views_property(self):
        """Product model gallery_views property provides four useful photo views."""
        from core.models import ProductImage

        self.p1.image = uploaded_test_image('gallery-main.png')
        self.p1.save()
        for index, image_type in enumerate(['doors_open', 'features', 'side'], start=1):
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image(f'gallery-extra-{index}.png'),
                image_type=image_type,
                display_order=index,
            )
        views = self.p1.gallery_views
        self.assertEqual(len(views), 4)
        keys = [v['key'] for v in views]
        self.assertEqual(keys, ['front', 'doors_open', 'features', 'side'])
        self.assertEqual(views[0]['title'], 'Front View')
        self.assertEqual(views[1]['title'], 'Doors Open')
        self.assertEqual(views[2]['title'], 'Features')
        self.assertEqual(views[3]['title'], 'Side View')

    def test_gallery_keeps_distinct_front_photo_and_deduplicates_primary(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from core.models import ProductImage

        primary_image = uploaded_test_image('primary-front.png')
        primary_contents = primary_image.read()
        primary_image.seek(0)
        self.p1.image = primary_image
        self.p1.save()

        ProductImage.objects.create(
            product=self.p1,
            image=SimpleUploadedFile(
                'duplicate-front.png', primary_contents, content_type='image/png'
            ),
            image_type='front',
            display_order=1,
        )
        distinct_front = ProductImage.objects.create(
            product=self.p1,
            image=uploaded_test_image('alternate-front.png'),
            image_type='front',
            display_order=2,
        )

        views = self.p1.gallery_views
        self.assertEqual([view['key'] for view in views], ['front', 'front'])
        self.assertEqual(
            [view['gallery_image_id'] for view in views],
            [None, distinct_front.id],
        )

    def test_11_customer_cannot_access_django_admin(self):
        """Regular customer cannot access /admin/."""
        self.client.force_login(self.customer)
        response = self.client.get('/admin/')
        # Django redirects non-staff user to admin login or denies
        self.assertIn(response.status_code, [302, 403])

    def test_12_staff_access_django_admin(self):
        """Staff/superuser can access /admin/."""
        self.client.force_login(self.admin_user)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'FridgeSmart')

    def test_13_staff_access_stitch_admin_views(self):
        """Staff user can access all Stitch Admin Dashboard portal views."""
        self.client.force_login(self.admin_user)

        # 1. Products & Inventory
        r_prod = self.client.get('/admin/products/')
        self.assertEqual(r_prod.status_code, 200)
        self.assertContains(r_prod, 'Stock Management')

        # 2. Orders & Fulfillment
        r_orders = self.client.get('/admin/orders/')
        self.assertEqual(r_orders.status_code, 200)
        self.assertContains(r_orders, 'Order Fulfillment')

        # 3. Warranty & Service Claims
        r_warr = self.client.get('/admin/warranty/')
        self.assertEqual(r_warr.status_code, 200)
        self.assertContains(r_warr, 'Appliance Warranty Records')

        # 4. Support Tickets Desk
        r_tck = self.client.get('/admin/tickets/')
        self.assertEqual(r_tck.status_code, 200)
        self.assertContains(r_tck, 'Customer Care')

    def test_14_non_staff_denied_stitch_admin_views(self):
        """Regular customer is redirected away from Stitch Admin views."""
        self.client.force_login(self.customer)
        for endpoint in ['/admin/products/', '/admin/orders/', '/admin/warranty/', '/admin/tickets/']:
            r = self.client.get(endpoint)
            self.assertEqual(r.status_code, 302)

    def test_15_admin_update_product_stock(self):
        """Staff user can update refrigerator price and stock directly."""
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/update-product-stock/', {
            'product_id': self.p1.id,
            'price': '39999.00',
            'stock': '14',
        })
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.price, Decimal('39999.00'))
        self.assertEqual(self.p1.stock_quantity, 14)

    def test_16_admin_update_ticket_status(self):
        """Staff user can transition support ticket status and add resolution response."""
        from core.models import SupportTicket
        tck = SupportTicket.objects.create(
            user=self.customer,
            product=self.p1,
            issue_type='not_cooling',
            subject='Compressor fan inspection needed',
            description='Cooling coils require verification.',
            status='Open'
        )
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/update-ticket/', {
            'ticket_id': tck.ticket_id,
            'status': 'In Progress',
            'admin_response': 'Field technician assigned.',
        })
        self.assertEqual(response.status_code, 302)
        tck.refresh_from_db()
        self.assertEqual(tck.status, 'In Progress')
        self.assertEqual(tck.admin_response, 'Field technician assigned.')

    def test_admin_can_process_warranty_claim_from_warranty_desk(self):
        from core.models import SupportTicket

        claim = SupportTicket.objects.create(
            user=self.customer,
            product=self.p1,
            issue_type='warranty',
            subject='Warranty claim for cooling issue',
            description='The refrigerator stopped cooling.',
        )
        self.client.force_login(self.admin_user)

        desk_response = self.client.get('/admin/warranty/')
        self.assertEqual(desk_response.status_code, 200)
        self.assertContains(desk_response, f'name="ticket_id" value="{claim.ticket_id}"')
        self.assertContains(desk_response, 'name="admin_response"')
        self.assertContains(desk_response, 'name="warranty_decision"')

        update_response = self.client.post('/admin/update-ticket/', {
            'ticket_id': claim.ticket_id,
            'status': 'In Progress',
            'warranty_decision': 'Approved',
            'admin_response': 'Claim approved for technician inspection.',
            'return_to': 'warranty',
        })
        self.assertRedirects(update_response, '/admin/warranty/')
        claim.refresh_from_db()
        self.assertEqual(claim.status, 'In Progress')
        self.assertEqual(claim.warranty_decision, 'Approved')
        self.assertEqual(claim.admin_response, 'Claim approved for technician inspection.')

    def test_admin_ticket_update_rejects_invalid_status(self):
        from core.models import SupportTicket

        claim = SupportTicket.objects.create(
            user=self.customer,
            product=self.p1,
            issue_type='warranty',
            subject='Warranty claim status validation',
            description='Status values must be selected from allowed choices.',
        )
        self.client.force_login(self.admin_user)

        response = self.client.post('/admin/update-ticket/', {
            'ticket_id': claim.ticket_id,
            'status': 'Approved',
            'warranty_decision': 'Undecided',
            'admin_response': 'This update should not be saved.',
            'return_to': 'warranty',
        })
        self.assertRedirects(response, '/admin/warranty/')
        claim.refresh_from_db()
        self.assertEqual(claim.status, 'Open')
        self.assertEqual(claim.admin_response, '')

    def test_17_customer_account_portal_tabs(self):
        """Customer can access multi-tab portal: profile, orders, warranty, tickets, and wishlist."""
        self.client.force_login(self.customer)
        
        # 1. Orders tab
        r_orders = self.client.get('/orders/')
        self.assertEqual(r_orders.status_code, 200)
        self.assertContains(r_orders, 'My Orders &amp; Delivery Tracking')

        # 2. Warranty tab
        r_warr = self.client.get('/warranty/')
        self.assertEqual(r_warr.status_code, 200)
        self.assertContains(r_warr, 'Appliance Warranty Certificates')

        # 3. Customer Care tab
        r_tck = self.client.get('/customer-care/')
        self.assertEqual(r_tck.status_code, 200)
        self.assertContains(r_tck, 'Customer Care &amp; Support Tickets Desk')

        # 4. Wishlist tab
        r_wish = self.client.get('/wishlist/')
        self.assertEqual(r_wish.status_code, 200)
        self.assertContains(r_wish, 'My Saved Refrigerator Wishlist')

    def test_wishlist_controls_save_remove_and_show_saved_status(self):
        self.client.force_login(self.customer)

        catalog_response = self.client.get('/refrigerators/')
        self.assertContains(catalog_response, 'Add to Wishlist')
        self.assertContains(catalog_response, 'id="navWishlistLink"')

        add_response = self.client.post(
            f'/wishlist/toggle/{self.p1.id}/',
            {'next': '/refrigerators/'},
        )
        self.assertRedirects(add_response, '/refrigerators/')
        self.assertTrue(Wishlist.objects.filter(user=self.customer, product=self.p1).exists())

        for page in ('/', '/brands/'):
            response = self.client.get(page)
            self.assertContains(response, 'Remove from Wishlist')

        wishlist_response = self.client.get('/wishlist/')
        self.assertContains(wishlist_response, 'Remove from Wishlist')
        self.assertContains(wishlist_response, 'wishlist-nav-count')

        remove_response = self.client.post(
            f'/wishlist/toggle/{self.p1.id}/',
            {'next': '/wishlist/'},
        )
        self.assertRedirects(remove_response, '/wishlist/')
        self.assertFalse(Wishlist.objects.filter(user=self.customer, product=self.p1).exists())

    def test_wishlist_toggle_requires_post_and_login(self):
        self.client.force_login(self.customer)
        response = self.client.get(f'/wishlist/toggle/{self.p1.id}/')
        self.assertEqual(response.status_code, 405)

        self.client.logout()
        response = self.client.post(f'/wishlist/toggle/{self.p1.id}/')
        self.assertRedirects(response, f'/login/?next=/wishlist/toggle/{self.p1.id}/')

    def test_18_customer_support_ticket_submission(self):
        """Customer can submit a diagnostic support ticket directly from customer care desk."""
        from core.models import SupportTicket
        self.client.force_login(self.customer)
        response = self.client.post('/account/', {
            'action': 'create_ticket',
            'issue_type': 'not_cooling',
            'subject': 'Freezer frost building up on gasket',
            'description': 'Frost accumulation prevents door from sealing properly.',
            'product_id': str(self.p1.id),
        })
        self.assertEqual(response.status_code, 302)
        ticket = SupportTicket.objects.filter(user=self.customer, subject='Freezer frost building up on gasket').first()
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.issue_type, 'not_cooling')
        self.assertEqual(ticket.status, 'Open')

    def test_19_admin_classic_models_and_pages_matrix(self):
        """Staff administrator can access Admin Core pages and views directory matrix."""
        self.client.force_login(self.admin_user)
        response = self.client.get('/admin/core/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'System Directory, Pages &amp; ModelAdmin Hub')
        self.assertContains(response, 'Customer Shopper Pages &amp; Storefront Views')
        self.assertContains(response, 'Admin Operations Desks &amp; Console Hubs')
        self.assertContains(response, 'Interactive API Endpoints &amp; Mutation Actions')

    def test_20_admin_add_refrigerator_django_admin(self):
        """Staff administrator can successfully add a refrigerator through /admin/core/product/add/."""
        self.client.force_login(self.admin_user)
        post_data = {
            'name': 'Samsung 324L Curd Maestro Refrigerator',
            'brand': str(self.brand_samsung.id),
            'category': str(self.cat_double.id),
            'model_number': 'RT34T4513S8-TEST',
            'description': 'Convertible 5in1 with digital display.',
            'price': '31990.00',
            'original_price': '38990.00',
            'discount': '18',
            'capacity_litres': '324',
            'energy_rating': '3',
            'number_of_doors': '2',
            'cooling_technology': 'Twin Cooling Plus',
            'color': 'Refined Inox',
            'stock_quantity': '12',
            'is_active': 'on',
            '_save': 'Save',
            'gallery_images-TOTAL_FORMS': '0',
            'gallery_images-INITIAL_FORMS': '0',
            'gallery_images-MIN_NUM_FORMS': '0',
            'gallery_images-MAX_NUM_FORMS': '1000',
        }
        response = self.client.post('/admin/core/product/add/', post_data)
        self.assertEqual(response.status_code, 302)
        prod = Product.objects.filter(model_number='RT34T4513S8-TEST').first()
        self.assertIsNotNone(prod)
        self.assertEqual(prod.capacity_litres, 324)
        self.assertEqual(prod.stock_quantity, 12)

    def test_21_admin_create_product_quick_endpoint(self):
        """Staff administrator can add a refrigerator through the /admin/create-product/ modal endpoint."""
        self.client.force_login(self.admin_user)
        post_data = {
            'name': 'LG 423L Smart Inverter Double Door',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': 'GL-T432APZY-TEST',
            'price': '44990.00',
            'original_price': '52990.00',
            'capacity_litres': '423',
            'energy_rating': '3',
            'number_of_doors': '2',
            'cooling_technology': 'Door Cooling+',
            'color': 'Shiny Steel',
            'stock_quantity': '8',
            'description': 'Smart diagnosis and multi air flow.',
        }
        response = self.client.post('/admin/create-product/', post_data)
        self.assertEqual(response.status_code, 302)
        prod = Product.objects.filter(model_number='GL-T432APZY-TEST').first()
        self.assertIsNotNone(prod)
        self.assertEqual(prod.capacity_litres, 423)
        self.assertEqual(prod.stock_quantity, 8)
        # Verify StockHistory was created
        from core.models import StockHistory
        history = StockHistory.objects.filter(product=prod).first()
        self.assertIsNotNone(history)
        self.assertEqual(history.remaining_stock, 8)

    def test_22_admin_edit_product(self):
        """Staff administrator can edit an existing refrigerator's specifications and stock."""
        self.client.force_login(self.admin_user)
        post_data = {
            'product_id': self.p1.id,
            'name': '340L Smart Inverter Double Door Ultra',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': 'TEST-LG-340-MOD',
            'price': '41990.00',
            'original_price': '49990.00',
            'capacity_litres': '340',
            'energy_rating': '5',
            'number_of_doors': '2',
            'cooling_technology': 'Linear Cooling 2.0',
            'color': 'Platinum Silver',
            'stock_quantity': '18',
            'description': 'Updated model description.',
            'is_active': '1',
        }
        response = self.client.post('/admin/edit-product/', post_data)
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.name, '340L Smart Inverter Double Door Ultra')
        self.assertEqual(self.p1.model_number, 'TEST-LG-340-MOD')
        self.assertEqual(self.p1.price, Decimal('41990.00'))
        self.assertEqual(self.p1.energy_rating, 5)
        self.assertEqual(self.p1.stock_quantity, 18)

    def test_23_admin_deactivate_product_preserves_order_history(self):
        """Deactivating a product keeps its record and existing order details intact."""
        order = Order.objects.create(
            user=self.customer,
            full_name='Test Shopper',
            phone='9876543210',
            address='123 Cooling Lane',
            city='Bangalore',
            state='Karnataka',
            pincode='560001',
            total_amount=self.p1.price,
        )
        item = OrderItem.objects.create(
            order=order,
            product=self.p1,
            price=self.p1.price,
            quantity=1,
        )
        self.client.force_login(self.admin_user)
        change_page = self.client.get(f'/admin/core/product/{self.p1.id}/change/')
        self.assertEqual(change_page.status_code, 200)

        self.assertEqual(self.client.get(f'/admin/core/product/{self.p1.id}/delete/').status_code, 403)
        response = self.client.post('/admin/set-product-status/', {
            'product_id': self.p1.id,
            'is_active': 'false',
        })
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        item.refresh_from_db()
        self.assertFalse(self.p1.is_active)
        self.assertTrue(Product.objects.filter(id=self.p1.id).exists())
        self.assertEqual(item.product, self.p1)
        self.assertTrue(Order.objects.filter(id=order.id).exists())
        self.assertEqual(self.client.get(f'/refrigerators/{self.p1.id}/').status_code, 404)

        response = self.client.post('/admin/set-product-status/', {
            'product_id': self.p1.id,
            'is_active': 'true',
        })
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        item.refresh_from_db()
        self.assertTrue(self.p1.is_active)
        self.assertEqual(item.product, self.p1)
        self.assertEqual(item.price, Decimal('38990.00'))

    def test_24_admin_delete_order(self):
        """Staff administrator can delete an order through the /admin/delete-order/ endpoint."""
        from core.models import Order
        order = Order.objects.create(
            user=self.customer,
            full_name='Test Shopper',
            phone='9876543210',
            address='123 Cooling Lane',
            city='Bangalore',
            state='Karnataka',
            pincode='560001',
            total_amount=Decimal('38990.00')
        )
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/delete-order/', {'order_id': order.order_id})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Order.objects.filter(order_id=order.order_id).exists())

    def test_25_admin_delete_ticket(self):
        """Staff administrator can delete a support ticket through the /admin/delete-ticket/ endpoint."""
        from core.models import SupportTicket
        ticket = SupportTicket.objects.create(
            user=self.customer,
            product=self.p1,
            issue_type='noise',
            subject='Unusual hum from compressor fan',
            description='Humming sound occurs every hour.',
            status='Open'
        )
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/delete-ticket/', {'ticket_id': ticket.ticket_id})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(SupportTicket.objects.filter(ticket_id=ticket.ticket_id).exists())

    def test_26_admin_create_brand_and_category(self):
        """Staff administrator can add new manufacturer brand and category from modal endpoints."""
        self.client.force_login(self.admin_user)
        # 1. Create brand
        r_brand = self.client.post('/admin/create-brand/', {
            'name': 'Panasonic',
            'description': 'Japanese Prime Fresh Inverter refrigeration.'
        })
        self.assertEqual(r_brand.status_code, 302)
        self.assertTrue(Brand.objects.filter(name='Panasonic').exists())

        # 2. Create category
        r_cat = self.client.post('/admin/create-category/', {
            'name': 'Triple Door',
            'description': 'Multi-zone multi-door refrigerators.'
        })
        self.assertEqual(r_cat.status_code, 302)
        self.assertTrue(Category.objects.filter(name='Triple Door').exists())

    def test_27_unauthenticated_storefront_access_and_protected_actions(self):
        """Guest visitors can freely browse catalog, product details, and cart, but require login for checkout & account."""
        # Publicly accessible storefront pages
        self.assertEqual(self.client.get('/refrigerators/').status_code, 200)
        self.assertEqual(self.client.get(f'/refrigerators/{self.p1.id}/').status_code, 200)
        self.assertEqual(self.client.get('/cart/').status_code, 200)

        # Protected pages requiring authentication
        r_checkout = self.client.get('/checkout/')
        self.assertEqual(r_checkout.status_code, 302)
        self.assertIn('/login/', r_checkout.url)

        r_account = self.client.get('/account/')
        self.assertEqual(r_account.status_code, 302)
        self.assertIn('/login/', r_account.url)

    def test_payment_page_shows_order_qr_and_customer_facing_payment_title(self):
        order = Order.objects.create(
            user=self.customer,
            full_name='Test Customer',
            email='customer@example.com',
            phone='1234567890',
            address='1 Test Street',
            city='Test City',
            state='Test State',
            pincode='123456',
            subtotal=Decimal('38990.00'),
            delivery_charge=Decimal('0.00'),
            total_amount=Decimal('38990.00'),
            payment_status='Pending',
            order_status='Pending Payment',
        )
        self.client.force_login(self.customer)

        response = self.client.get(f'/payment/{order.order_id}/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<h1 class="page-title">Payment Gateway</h1>', html=True)
        self.assertContains(response, 'Google Pay')
        self.assertContains(response, 'PhonePe')
        self.assertContains(response, 'Amazon Pay')
        self.assertContains(response, 'data-upi-app="gpay"')
        self.assertContains(response, 'data-upi-app="phonepe"')
        self.assertContains(response, 'data-upi-app="amazon_pay"')
        self.assertContains(response, 'Order QR Code')
        self.assertContains(response, 'This QR code does not request a bank payment.')
        self.assertNotContains(response, 'Demo Payment Gateway')

        match = re.search(rb'data:image/png;base64,([^"]+)', response.content)
        self.assertIsNotNone(match)
        qr_image = base64.b64decode(match.group(1))
        from PIL import Image
        image = Image.open(BytesIO(qr_image))
        self.assertEqual(image.format, 'PNG')
        self.assertGreater(image.width, 0)
        self.assertGreater(image.height, 0)
        self.assertGreater(len(image.getcolors(maxcolors=2) or []), 1)

        payment_response = self.client.post(
            f'/payment/{order.order_id}/',
            {'payment_method': 'UPI', 'upi_app': 'phonepe'},
        )
        self.assertRedirects(
            payment_response,
            f'/order-confirmation/{order.order_id}/',
        )
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'Completed')
        self.assertEqual(order.payment.demo_reference, 'UPI payment simulation (PhonePe)')

    def test_28_admin_delete_individual_gallery_image(self):
        """Staff administrator can delete an individual gallery picture via /admin/delete-product-image/."""
        from core.models import ProductImage
        img = ProductImage.objects.create(
            product=self.p1,
            image_type='features',
            display_order=3,
            caption='Compressor diagnostic view'
        )
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/delete-product-image/', {'image_id': img.id})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ProductImage.objects.filter(id=img.id).exists())

    def test_29_admin_edit_product_images_management(self):
        """Staff administrator can clear the main photo and delete gallery photos via /admin/edit-product/."""
        from core.models import ProductImage

        # Attach main image and two gallery images
        self.p1.image = uploaded_test_image("fridge.png")
        self.p1.save()

        g1 = ProductImage.objects.create(product=self.p1, image_type='front', display_order=1)
        g2 = ProductImage.objects.create(product=self.p1, image_type='doors_open', display_order=2)

        self.client.force_login(self.admin_user)
        new_extra = uploaded_test_image("extra.png")

        post_data = {
            'product_id': self.p1.id,
            'name': self.p1.name,
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': self.p1.model_number,
            'price': str(self.p1.price),
            'capacity_litres': str(self.p1.capacity_litres),
            'clear_image': '1',  # Clear main image
            'delete_gallery_ids': [str(g1.id)],  # Delete g1
            'extra_images': [new_extra],  # Add extra
        }
        response = self.client.post('/admin/edit-product/', post_data)
        self.assertEqual(response.status_code, 302)

        self.p1.refresh_from_db()
        # Main image should be cleared
        self.assertFalse(bool(self.p1.image))
        # g1 should be deleted
        self.assertFalse(ProductImage.objects.filter(id=g1.id).exists())
        # g2 should remain
        self.assertTrue(ProductImage.objects.filter(id=g2.id).exists())
        # Extra image was added
        self.assertEqual(self.p1.gallery_images.count(), 2)  # g2 + new extra

    def test_30_admin_create_product_with_extra_images(self):
        """Staff administrator can create a new refrigerator with extra gallery images attached."""
        from core.models import ProductImage

        self.client.force_login(self.admin_user)
        main_img = uploaded_test_image("main.png")
        extra_img1 = uploaded_test_image("extra1.png")
        extra_img2 = uploaded_test_image("extra2.png")
        extra_img3 = uploaded_test_image("extra3.png")

        post_data = {
            'name': 'Haier 531L Side By Side Inverter Refrigerator',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': 'HRF-622SS-TEST',
            'price': '56990.00',
            'original_price': '65990.00',
            'capacity_litres': '531',
            'energy_rating': '4',
            'number_of_doors': '2',
            'cooling_technology': 'Twin Inverter',
            'color': 'Black Steel',
            'stock_quantity': '6',
            'image': main_img,
            'extra_images': [extra_img1, extra_img2, extra_img3],
        }
        response = self.client.post('/admin/create-product/', post_data)
        self.assertEqual(response.status_code, 302)

        prod = Product.objects.filter(model_number='HRF-622SS-TEST').first()
        self.assertIsNotNone(prod)
        self.assertTrue(bool(prod.image))
        # Verify extra images were created
        self.assertEqual(prod.total_photos_count, 4)
        self.assertEqual(prod.gallery_images.count(), 3)

    def test_31_admin_create_product_rejects_more_than_four_photos(self):
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/create-product/', {
            'name': 'Photo Limit Refrigerator',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': 'PHOTO-LIMIT-TEST',
            'price': '24990.00',
            'capacity_litres': '250',
            'image': uploaded_test_image('primary.png'),
            'extra_images': [
                uploaded_test_image('extra1.png'),
                uploaded_test_image('extra2.png'),
                uploaded_test_image('extra3.png'),
                uploaded_test_image('extra4.png'),
            ],
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Product.objects.filter(model_number='PHOTO-LIMIT-TEST').exists())

    def test_32_admin_product_list_includes_inactive_products(self):
        inactive_product = Product.objects.create(
            name='Inactive Listing Test',
            brand=self.brand_lg,
            category=self.cat_double,
            model_number='INACTIVE-TEST',
            price=Decimal('19990.00'),
            capacity_litres=200,
            is_active=False,
        )
        self.client.force_login(self.admin_user)
        response = self.client.get('/admin/products/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, inactive_product.name)
        self.assertContains(response, 'Inactive · hidden from storefront')
        self.assertContains(response, 'Activate')
        for input_id in (
            'add_extra_images_input_1',
            'add_extra_images_input_2',
            'add_extra_images_input_3',
            'edit_extra_images_input_1',
            'edit_extra_images_input_2',
            'edit_extra_images_input_3',
        ):
            self.assertContains(response, f'id="{input_id}"')

    def test_33_admin_edit_rejects_photos_over_four(self):
        from core.models import ProductImage

        self.p1.image = uploaded_test_image('primary.png')
        self.p1.save()
        for index in range(3):
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image(f'gallery-{index}.png'),
                image_type='features',
                display_order=index + 1,
            )

        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/edit-product/', {
            'product_id': self.p1.id,
            'name': self.p1.name,
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': self.p1.model_number,
            'price': str(self.p1.price),
            'capacity_litres': str(self.p1.capacity_litres),
            'extra_images': [uploaded_test_image('too-many.png')],
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.p1.total_photos_count, 4)

    def test_34_stock_update_rejects_invalid_values(self):
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/update-product-stock/', {
            'product_id': self.p1.id,
            'stock': '-3',
        }, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 400)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.stock_quantity, 10)

        empty_price = self.client.post('/admin/update-product-stock/', {
            'product_id': self.p1.id,
            'price': '',
        }, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(empty_price.status_code, 400)

    def test_35_model_enforces_four_photo_limit(self):
        from core.models import ProductImage

        for index in range(5):
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image('same-photo.png'),
                image_type='features',
                display_order=index + 1,
            )
        self.assertEqual(len(self.p1.gallery_views), 1)
        self.assertEqual(self.p1.total_photos_count, 1)

    def test_36_admin_rejects_non_image_uploads(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/create-product/', {
            'name': 'Invalid Photo Refrigerator',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': 'INVALID-PHOTO-TEST',
            'price': '21990.00',
            'capacity_litres': '220',
            'image': SimpleUploadedFile('not-an-image.png', b'not really an image', content_type='image/png'),
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Product.objects.filter(model_number='INVALID-PHOTO-TEST').exists())

    def test_37_missing_media_file_is_not_shown_as_a_real_photo(self):
        from core.models import ProductImage

        ProductImage.objects.create(
            product=self.p1,
            image='products/gallery/missing-photo.png',
            image_type='front',
        )
        self.assertEqual(self.p1.total_photos_count, 0)
        self.assertFalse(any(view['is_uploaded'] for view in self.p1.gallery_views))
        self.client.force_login(self.customer)
        response = self.client.get(f'/refrigerators/{self.p1.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('class="pdp-thumb-card', response.content.decode())
        self.assertNotContains(response, 'gallery_slot_doors_open.svg')

    def test_38_edit_can_replace_one_of_four_gallery_photos_with_primary(self):
        from core.models import ProductImage

        gallery_images = [
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image(f'legacy-{index}.png'),
                image_type='features',
                display_order=index + 1,
            )
            for index in range(4)
        ]
        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/edit-product/', {
            'product_id': self.p1.id,
            'name': self.p1.name,
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': self.p1.model_number,
            'price': str(self.p1.price),
            'capacity_litres': str(self.p1.capacity_litres),
            'image': uploaded_test_image('new-primary.png'),
            'delete_gallery_ids': [str(gallery_images[0].id)],
        })
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.total_photos_count, 4)

    def test_39_admin_can_edit_legacy_product_without_adding_photos(self):
        from core.models import ProductImage

        for index in range(5):
            ProductImage.objects.create(
                product=self.p1,
                image=uploaded_test_image(f'legacy-over-limit-{index}.png'),
                image_type='features',
                display_order=index + 1,
            )

        self.client.force_login(self.admin_user)
        response = self.client.post('/admin/edit-product/', {
            'product_id': self.p1.id,
            'name': 'Legacy Product Updated',
            'brand': str(self.brand_lg.id),
            'category': str(self.cat_double.id),
            'model_number': self.p1.model_number,
            'price': str(self.p1.price),
            'capacity_litres': str(self.p1.capacity_litres),
        })
        self.assertEqual(response.status_code, 302)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.name, 'Legacy Product Updated')
        self.assertEqual(self.p1.total_photos_count, 5)

    def test_order_confirmation_offers_printable_invoice(self):
        from core.models import Order

        order = Order.objects.create(
            user=self.customer,
            full_name='Test Customer',
            email=self.customer.email,
            phone='9876543210',
            address='123 Cooling Lane',
            city='Bangalore',
            state='Karnataka',
            pincode='560001',
            subtotal=Decimal('38990.00'),
            total_amount=Decimal('38990.00'),
            payment_method='CARD',
        )
        self.client.force_login(self.customer)

        response = self.client.get(f'/order-confirmation/{order.order_id}/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Print Invoice')
        self.assertContains(response, 'onclick="window.print()"')
        self.assertContains(response, order.order_id)
        self.assertContains(response, 'Credit / Debit Card')
        self.assertNotContains(response, 'Credit / Debit Card Demo')
