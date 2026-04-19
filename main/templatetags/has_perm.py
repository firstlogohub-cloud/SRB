from django import template


register = template.Library() 

@register.filter(name='has_perm') 
def has_perm(user, perm_name):
    return user.user_permissions.filter(codename=perm_name).exists()