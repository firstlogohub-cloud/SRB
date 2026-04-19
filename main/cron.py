from django_cron import CronJobBase, Schedule
from datetime import datetime
from decimal import Decimal
from .models import *
from django.utils.translation import ugettext as _
# cron job class that adds salary to employee credit every month
class CheckSalary(CronJobBase):
    RUN_EVERY_MINS = 1 # every 1 min

    schedule = Schedule(run_every_mins=RUN_EVERY_MINS)
    code = 'main.check_salary'    # a unique code

    def do(self):
        # print("inside do")
        employees = Employee.objects.filter(status="active")
        for emp in employees:
            if emp.deal_type == "only salary" or emp.deal_type == "salary and commission":
                if emp.join_date.month == datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0).month and emp.join_date.year == datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0).year:
                    # print("this month emp: ",emp.name)
                    employee_join_date = emp.join_date.date()
                    today_date = datetime.now().date()
                    no_of_work_days = today_date - employee_join_date
                    if emp.salary is None:
                        salary = 0
                    else:
                        salary = emp.salary
                    salary_per_day = Decimal(salary) / 30
                    salary = salary_per_day * no_of_work_days.days
                    # print("salary is: ",salary)
                else:
                    # print("not this month emp: ",emp.name)
                    salary = emp.salary
                emp_salary = EmpSalary()
                emp_salary.amount = salary
                emp_salary.employee = emp
                emp_salary.branch = emp.branch
                emp_salary.save()


