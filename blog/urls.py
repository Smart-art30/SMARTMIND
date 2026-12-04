from django.urls import path
from . import views
from .views import add_post


app_name = "blog"


urlpatterns = [
    path("", views.home, name="home"),
    path("trending/", views.trending, name="trending"),
    path("add/", add_post, name="add_post"),
    path("category/<slug:slug>/", views.category_post, name="category_post"),
    path("posts/<slug:slug>/", views.post_detail, name="post_detail"),
    path("posts/<slug:slug>/like/", views.like_toggle, name="like_toggle"),
    path("posts/<slug:slug>/comment/", views.add_comment, name="add_comment"),
    path("post/<slug:slug>/react/", views.post_react, name="post_react"),
    path("post/<slug:slug>/comment/<int:comment_id>/reply/", views.add_reply, name="add_reply"),
    path("posts/<int:pk>/edit/", views.edit_post, name="edit_post"),
    path("posts/<int:pk>/delete/", views.delete_post, name="delete_post"),
    path("comment/<int:comment_id>/like/", views.comment_like_toggle, name="comment_like_toggle"),
    path("comment/<int:comment_id>/react/", views.comment_react, name="comment_react"),
    path("comment/<int:comment_id>/edit/", views.comment_edit, name="comment_edit"),
    path("comment/<int:comment_id>/delete/", views.comment_delete, name="comment_delete"),
    path("images/<int:image_id>/remove/", views.remove_image, name="remove_image"),
    path("video/remove/", views.remove_video, name="remove_video"),
    path("documents/<int:pk>/remove/", views.remove_document, name="remove_document"),
    path("attachment/<int:attachment_id>/download/", views.download_attachment, name="download_attachment"),

    # M-Pesa Daraja payments
    path("post/<slug:slug>/paywall/", views.paywall, name="paywall"),
    path("paywall/<slug:slug>/initialize/", views.initialize_mpesa_payment, name="initialize_mpesa_payment"),
    path("mpesa/callback/", views.mpesa_callback, name="mpesa_callback"),
    # Paystack payments
    path(
    "paywall/<slug:slug>/initialize-paystack/",
    views.initialize_paystack_payment,
    name="initialize_paystack_payment",
),
    path(
    "payments/paystack/callback/",
    views.paystack_callback,
    name="paystack_callback",
),
    path("post/<slug:slug>/mpesa-status/",views.mpesa_payment_status,
    name="mpesa_payment_status",
),
    path(
    "post/<slug:slug>/attachments/",
    views.post_attachments,
    name="post_attachments",
),
    # Wallet
    path("wallet/", views.creator_wallet, name="creator_wallet"),
    path("wallet/management/", views.creator_wallet_management, name="creator_wallet_management"),

    # Wallet
    path("wallet/", views.creator_wallet, name="creator_wallet"),
    path(
        "wallet/withdraw/",
        views.creator_wallet_withdrawal,
        name="creator_wallet_withdrawal",
    ),
    path(
        "wallet/management/",
        views.creator_wallet_management,
        name="creator_wallet_management",
    ),
    path(
        "wallet/management/<int:payout_id>/approve/",
        views.creator_payout_approve,
        name="creator_payout_approve",
    ),
    path(
        "wallet/management/<int:payout_id>/reject/",
        views.creator_payout_reject,
        name="creator_payout_reject",
    ),
    path(
        "wallet/management/<int:payout_id>/paid/",
        views.creator_payout_mark_paid,
        name="creator_payout_mark_paid",
    ),
    
]

