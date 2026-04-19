from django import template
register = template.Library() 

@register.filter(name='make_sum') 
def make_sum(a, b):
    return a+b