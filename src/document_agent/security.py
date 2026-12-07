from pwdlib import PasswordHash
 password_hash = PasswordHash.recommend()

 def hash_password(password: str)->str:
    """convert a plain text password into a secure hash"""
    return password_hash.hash(password)

def verify_password(password:str, hash_password:str)->bool:
    """checks whether a password matches its stored hash"""
    return password_hash.verify(password,hashed_password)