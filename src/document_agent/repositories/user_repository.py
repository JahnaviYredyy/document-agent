from sqlalchemy.orm import Session
from document_agent.database.db_models import UserModel

class UserRepository:
    def __init__(self,db: Session):
        self.db = db
    def get_by_email(self,email:str):
        """Checks whether an email is already registered"""
        return(
            self.db.query(UserModel)
            .filter(UserModel.email == email)
            .first()
        )
    
    def get_by_id(self,user_id:str):
        """find a user using their id"""
        return(
            self.db.query(UserModel)
            .filter(UserModel.id == user_id)
            .first()
        )
    
    def create(self,user:UserModel):
        """Saves a new user in the database"""
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user