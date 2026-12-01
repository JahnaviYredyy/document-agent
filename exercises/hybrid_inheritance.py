class Employee:
    def show_employee(self):
        print("Employee details")
    
class Developer(Employee):
    def write_code(self):
        print("Wrting code")
class Tester(Employee):
    def test_code(self):
        print("Testing code")

class TeamLead(Developer,Tester):
    def manage_team(self):
        print("Managing Team")

team_lead=TeamLead()
team_lead.show_employee()
team_lead.write_code()
team_lead.test_code()
team_lead.manage_team()




