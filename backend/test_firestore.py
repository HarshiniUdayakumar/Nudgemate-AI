from services.date_resolution import resolve_due_date

print("Tomorrow:", resolve_due_date("tomorrow"))
print("Friday:", resolve_due_date("Friday"))
print("Next Monday:", resolve_due_date("next Monday"))
print("In 3 days:", resolve_due_date("in 3 days"))