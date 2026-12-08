from pydantic import BaseModel, EmailStr, Field 

class UserRegister(BaseModel):         #Validates new user registration details
    email:EmailStr
    password: str = Field(min_length=8,max_length=128)

class UserLogin(BaseModel):            #Validates login credentials
    email:EmailStr
    password:str

class UserResponse(BaseModel):         #Controls which user details are returned by API
    id:str
    email:EmailStr
    model_config = {"from_attributes":True}
