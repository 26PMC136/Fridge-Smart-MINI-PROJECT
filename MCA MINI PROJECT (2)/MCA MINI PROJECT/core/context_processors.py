"""
FridgeSmart - Global Template Context Processors

Injects real-time shopping cart count and customer wishlist count into all rendered templates.
"""

from .models import Wishlist, Product


def fridgesmart_context(request):
    """
    Provides global counters for cart, wishlist, and compare items across all templates.
    """
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values()) if isinstance(cart, dict) else 0

    compare_list = request.session.get('compare_list', [])
    compare_count = len(compare_list) if isinstance(compare_list, list) else 0

    wishlist_count = 0
    if request.user.is_authenticated:
        wishlist_count = Wishlist.objects.filter(user=request.user).count()

    return {
        'global_cart_count': cart_count,
        'global_compare_count': compare_count,
        'global_wishlist_count': wishlist_count,
    }
