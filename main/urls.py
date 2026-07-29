from django.urls import path
from . import views
from subscriptions import notification_views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.sitemaps.views import sitemap
from .sitemaps import StaticSitemap
# app_name = "main"

sitemaps = {
    'static':StaticSitemap
}

urlpatterns = [
    path('', views.home, name="home"),
    path("branch/<slug:slug>", views.branch_details, name="branch_details"),
    path('dashboard', views.index, name="index"),
    path('branches_list/', views.branches_list, name="branches_list"),
    path('subscription/payment/', views.subscription_payment, name="subscription_payment"),
    path('subscription/packages/change/', views.renew_subscription_package, name="renew_subscription_package"),
    path('employees/', views.employees, name="employees"),
    path('create_employee/', views.create_employee, name="create_employee"),
    path('update_employee/<str:pk>', views.update_employee, name="update_employee"),
    path('delete_employee/<str:pk>', views.delete_employee, name="delete_employee"),
    path('employees_reckonings_list', views.employees_reckonings_list, name="employees_reckonings_list"),
    path('print_employee_reckoning/<str:pk>', views.print_employee_reckoning, name="print_employee_reckoning"),

    path('services/', views.services, name="services"),
    path('create_service/', views.create_service, name="create_service"),
    path('update_service/<str:pk>', views.update_service, name="update_service"),
    path('delete_service/<str:pk>', views.delete_service, name="delete_service"),

    path('products/', views.products, name="products"),
    path('create_product/', views.create_product, name="create_product"),
    path('update_product/<str:pk>', views.update_product, name="update_product"),
    path('delete_product/<str:pk>', views.delete_product, name="delete_product"),

    path('incidental_products/', views.incidental_products, name="incidental_products"),
    path('create_incidental_product/', views.create_incidental_product, name="create_incidental_product"),
    path('update_incidental_product/<str:pk>', views.update_incidental_product, name="update_incidental_product"),
    path('delete_incidental_product/<str:pk>', views.delete_incidental_product, name="delete_incidental_product"),

    path('customers/', views.customers, name="customers"),
    path('create_customer/', views.create_customer, name="create_customer"),
    path('customer_profile/<str:pk>', views.customer_profile, name="customer_profile"),
    path('update_customer/<str:pk>', views.update_customer, name="update_customer"),
    path('delete_customer/<str:pk>', views.delete_customer, name="delete_customer"),

    path('providers/', views.providers, name="providers"),
    path('create_provider/', views.create_provider, name="create_provider"),
    path('update_provider/<str:pk>', views.update_provider, name="update_provider"),
    path('delete_provider/<str:pk>', views.delete_provider, name="delete_provider"),

    path('purchases/', views.purchases, name="purchases"),
    path('create_purchase/', views.create_purchase, name="create_purchase"),
    path('get_purchase_invoice/<str:pk>', views.get_purchase_invoice, name="get_purchase_invoice"),
    # path('update_purchase/<str:pk>', views.update_purchase, name="update_purchase"),
    path('delete_purchase/<str:pk>', views.delete_purchase, name="delete_purchase"),
    path('purchases_report', views.purchases_report, name="purchases_report"),

    path('incidental_purchases/', views.incidental_purchases, name="incidental_purchases"),
    path('create_incidental_purchase/', views.create_incidental_purchase, name="create_incidental_purchase"),
    path('get_incidental_purchase_invoice/<str:pk>', views.get_incidental_purchase_invoice, name="get_incidental_purchase_invoice"),
    # path('update_purchase/<str:pk>', views.update_purchase, name="update_purchase"),
    path('delete_incidental_purchase/<str:pk>', views.delete_incidental_purchase, name="delete_incidental_purchase"),

    path('orders/', views.orders, name="orders"),
    path('orders/credit-note/<int:order_id>/', views.create_credit_note, name='create_credit_note'),
    path('orders/debit-note/<int:order_id>/', views.create_debit_note, name='create_debit_note'),
    path('deleted_orders/', views.deleted_orders, name="deleted_orders"),
    path('create_order/', views.create_order, name="create_order"),
    path('create_order/<int:from_booking>/', views.create_order, name="create_order"),
    # path('update_order/<str:pk>', views.update_order, name="update_order"),
    path('delete_order/<str:pk>', views.delete_order, name="delete_order"),
    path('get_invoice/<str:pk>', views.get_invoice, name="get_invoice"),
    path('show_invoice/<str:pk>', views.show_invoice, name="show_invoice"),
    path('sales_report', views.sales_report, name="sales_report"),
    
    path('services_report', views.services_report, name="services_report"),
    

    path('get_print/<str:pk>', views.get_print, name="get_print"),
    path('get_purchases_print/<str:pk>', views.get_purchases_print, name="get_purchases_print"),

    path('startshift/', views.start_shift, name="startshift"),
    path('performstartshift/', views.perform_start_shift, name="performstartshift"),
    path('reopen_last_shift/', views.reopen_last_shift, name="reopen_last_shift"),

    path('performendshift/', views.perform_end_shift, name="performendshift"),

    path('commissions/', views.commissions, name="commissions"),
    path('update_commission/<str:pk>', views.update_commission, name="update_commission"),
    # path('update_target_commission/<str:pk>', views.update_target_commission, name="update_target_commission"),

    path('select_branch/<str:pk>', views.select_branch, name="select_branch"),

    path('cashier_cash_progress', views.cashier_cash_progress, name='cashier_cash_progress'),
    path('branch_credit_progress', views.branch_credit_progress, name='branch_credit_progress'),

    path('days_report', views.days_report, name='days_report'),

    path('get_day_commission_report/<str:pk>', views.get_day_commission_report, name="get_day_commission_report"),
    path('print_day_commission_report/<str:pk>', views.print_day_commission_report, name="print_day_commission_report"),

    path('total_commissions_report/', views.total_commissions_report, name="total_commissions_report"),
    
    path('employee_report/', views.employee_report, name="employee_report"),
    path('detailed_employee_report/', views.detailed_employee_report, name="detailed_employee_report"),

    path('sales_tax_report/', views.sales_tax_report, name="sales_tax_report"),
    path('purchases_tax_report/', views.purchases_tax_report, name="purchases_tax_report"),

    path('deductions/', views.deductions, name="deductions"),
    path('create_deduction/', views.create_deduction, name="create_deduction"),
    path('update_deduction/<str:pk>', views.update_deduction, name="update_deduction"),
    path('delete_deduction/<str:pk>', views.delete_deduction, name="delete_deduction"),
    path('print_deduction/<str:pk>', views.print_deduction, name="print_deduction"),

    path('advances/', views.advances, name="advances"),
    path('create_advance/', views.create_advance, name="create_advance"),
    path('update_advance/<str:pk>', views.update_advance, name="update_advance"),
    path('delete_advance/<str:pk>', views.delete_advance, name="delete_advance"),
    path('print_advance/<str:pk>', views.print_advance, name="print_advance"),


    path('employee_credits/', views.employee_credits, name="employee_credits"),
    path('branch_credit_progress/', views.branch_credit_progress, name="branch_credit_progress"),


    path('reckoning/', views.reckoning, name="reckoning"),# closing accounts template
    path('create_reckoning/', views.create_reckoning, name="create_reckoning"),# save reckoning
    path('delete_reckoning/<str:pk>', views.delete_reckoning, name="delete_reckoning"),
    path('print_reckoning/<str:pk>', views.print_reckoning, name="print_reckoning"),

    path('cashier_reckoning/', views.cashier_reckoning, name="cashier_reckoning"),# closing accounts template
    path('create_cashier_reckoning/', views.create_cashier_reckoning, name="create_cashier_reckoning"),# save reckoning
    path('delete_cashier_reckoning/<str:pk>', views.delete_cashier_reckoning, name="delete_cashier_reckoning"),
    path('print_cashier_reckoning/<str:pk>', views.print_cashier_reckoning, name="print_cashier_reckoning"),

    # path('create_cashier_target_reckoning/', views.create_cashier_target_reckoning, name="create_cashier_target_reckoning"),# save reckoning


    path('reckoning_report/', views.reckoning_report, name="reckoning_report"),# deduction reckoning report
    path('commissions_reckoning_report/', views.commissions_reckoning_report, name="commissions_reckoning_report"),# commission reckoning report

    path('users/', views.users, name="users"),
    path('create_user/', views.create_user, name="create_user"),
    path('update_user/<str:pk>', views.update_user, name="update_user"),


    path('page_not_found/', views.page_not_found, name="page_not_found"),

    path('salary_reckoning/', views.salary_reckoning, name="salary_reckoning"),
    path('update_salary/<str:pk>', views.update_salary, name="update_salary"),


    path('employee_reckoning/<str:pk>', views.employee_reckoning, name="employee_reckoning"), #close employee and trun his status to inactive (end of career)

    path('salary_path_report/', views.salary_path_report, name="salary_path_report"),



    path('service_providers/', views.service_providers, name="service_providers"),
    path('create_service_provider/', views.create_service_provider, name="create_service_provider"),
    path('update_service_provider/<str:pk>', views.update_service_provider, name="update_service_provider"),
    path('delete_service_provider/<str:pk>', views.delete_service_provider, name="delete_service_provider"),


    path('general_expenses_items/', views.general_expenses_items, name="general_expenses_items"),
    path('create_general_expenses_item/', views.create_general_expenses_item, name="create_general_expenses_item"),
    path('update_general_expenses_item/<str:pk>', views.update_general_expenses_item, name="update_general_expenses_item"),
    path('delete_general_expenses_item/<str:pk>', views.delete_general_expenses_item, name="delete_general_expenses_item"),


    path('taxable_general_expenses', views.taxable_general_expenses, name="taxable_general_expenses"),
    path('create_taxable_general_expenses', views.create_taxable_general_expenses, name="create_taxable_general_expenses"),
    path('delete_taxable_general_expenses/<str:pk>', views.delete_taxable_general_expenses, name="delete_taxable_general_expenses"),

    path('untaxable_general_expenses', views.untaxable_general_expenses, name="untaxable_general_expenses"),
    path('create_untaxable_general_expenses', views.create_untaxable_general_expenses, name="create_untaxable_general_expenses"),
    path('delete_untaxable_general_expenses/<str:pk>', views.delete_untaxable_general_expenses, name="delete_untaxable_general_expenses"),

    path('cashier_feeds/', views.cashier_feeds, name="cashier_feeds"),
    path('create_cashier_feed/', views.create_cashier_feed, name="create_cashier_feed"),
    path('delete_cashier_feed/<str:pk>', views.delete_cashier_feed, name="delete_cashier_feed"),
    path('print_cashier_feed/<str:pk>', views.print_cashier_feed, name="print_cashier_feed"),

    path('cashier_deducts/', views.cashier_deducts, name="cashier_deducts"),
    path('create_cashier_deduct/', views.create_cashier_deduct, name="create_cashier_deduct"),
    path('delete_cashier_deduct/<str:pk>', views.delete_cashier_deduct, name="delete_cashier_deduct"),
    path('print_cashier_deduct/<str:pk>', views.print_cashier_deduct, name="print_cashier_deduct"),


    path('print_sales_report', views.print_sales_report, name="print_sales_report"),
    path('profit_loss', views.profit_loss, name="profit_loss"),
    path('profit_loss_range', views.profit_loss_range, name="profit_loss_range"),
    
    path('print_purchases_report', views.print_purchases_report, name="print_purchases_report"),
    # path('excel_sales_report', views.excel_sales_report, name='excel_sales_report'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),

    path('fill_customers', views.fill_customers, name="fill_customers"),
    path('advances_deductions_report', views.advances_deductions_report, name="advances_deductions_report"),
    
    path('manage_permissions', views.manage_permissions, name="manage_permissions"),
    path('update_permissions', views.update_permissions, name="update_permissions"),
    path('assign_permissions', views.assign_permissions, name="assign_permissions"),
    path("settings/salon/", views.salon_update, name="salon_update_data"),
    path("settings/branch/", views.branch_update, name="branch_update_data"),
    path("notifications/", notification_views.notifications_page, name="notifications_page"),
    path("notifications/feed/", notification_views.notifications_feed, name="notifications_feed"),
    path("notifications/mark-read/", notification_views.notifications_mark_read, name="notifications_mark_read"),
    path("notifications/open/<int:pk>/", notification_views.notifications_open, name="notifications_open"),

]
urlpatterns += static(settings.STATIC_URL,document_root=settings.STATIC_ROOT)
urlpatterns += static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)
