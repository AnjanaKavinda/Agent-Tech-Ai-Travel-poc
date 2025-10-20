import os
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Union
import uuid

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext

# Assuming shared.utils.logging is available from previous context
# For this self-contained example, I'll define a basic setup if not implicitly available.
try:
    from shared.utils.logging import setup_logging
except ImportError:
    def setup_logging():
        logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logging.info("shared.utils.logging not found, using basic logging setup.")

setup_logging()
logger = logging.getLogger(__name__)

########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

app = FastAPI()

# Configuration from environment variables
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "super-secret-secret-key-change-this-in-production")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60)) # Increased to 60 as per common practice

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# --- In-memory Database Simulation ---
class UserInDB(BaseModel):
    id: str
    email: Optional[EmailStr] = None
    password_hash: Optional[str] = None
    name: str
    provider: str # 'email', 'google', 'facebook' [cite: 676]
    preferences: Dict = {} # JSON string in DB, but Dict here for simplicity [cite: 677]
    created_at: datetime # [cite: 677]
    updated_at: datetime # [cite: 678]

# Simulate a users table [cite: 713]
fake_users_db: Dict[str, UserInDB] = {}
# Index for email to quickly check uniqueness [cite: 673]
fake_emails_index: Dict[str, str] = {} # email -> user_id

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

# --- JWT Functions ---
# tokenUrl points to the login endpoint where the token can be obtained [cite: 591]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth_service/login")

def create_access_token(data: Dict[str, str], expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    # The JWT is issued upon successful authentication [cite: 594]
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # Backend services verify the token and extract the user_id from its payload [cite: 590]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
        user = fake_users_db.get(user_id)
        if user is None:
            raise credentials_exception
        return user
    except JWTError:
        raise credentials_exception

# --- Request Models (from a.pdf) ---

class RegisterRequestEmail(BaseModel):
    method: str = "email" # [cite: 596]
    email: EmailStr # [cite: 597]
    password: str # [cite: 597]
    name: str # [cite: 598]

class RegisterRequestSocial(BaseModel):
    method: str # "google" or "facebook" [cite: 596]
    token: str # OAuth token from social identity provider [cite: 599]
    name: str # [cite: 598]

class RegisterResponse(BaseModel):
    token: str
    user: Dict[str, str] # "id" and "email" [cite: 279]

class LoginRequestEmail(BaseModel):
    method: str = "email"
    email: EmailStr
    password: str

class LoginRequestSocial(BaseModel):
    method: str # "google" or "facebook"
    token: str # OAuth token

class LoginResponse(BaseModel):
    token: str
    user: Dict[str, str] # "id" and "email"

class UpdateRequest(BaseModel):
    email: Optional[EmailStr] = None # [cite: 935]
    current_password: Optional[str] = None # [cite: 936]
    new_password: Optional[str] = None # [cite: 936]

class UpdateResponse(BaseModel):
    status: str
    message: str


# --- Auth Service Endpoints ---

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/auth_service/register", response_model=RegisterResponse, status_code=status.HTTP_200_OK)
async def register(request: Union[RegisterRequestEmail, RegisterRequestSocial]):
    now = datetime.utcnow()
    user_id = str(uuid.uuid4())

    if request.method == "email":
        # Validates the email format and checks for uniqueness in the users table [cite: 602]
        if fake_emails_index.get(request.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"error": "User already exists"}
            )
        # Validates the password against security policies. Hashes the provided password [cite: 603]
        hashed_password = get_password_hash(request.password)
        # Inserts a new record into the users table [cite: 604]
        user = UserInDB(
            id=user_id, # [cite: 671]
            email=request.email, # [cite: 672]
            password_hash=hashed_password, # [cite: 674]
            name=request.name, # [cite: 675]
            provider="email", # [cite: 676]
            created_at=now, # [cite: 677]
            updated_at=now # [cite: 678]
        )
    elif request.method in ["google", "facebook"]:
        # Verifies the provided oauth_token with the respective social identity provider (or Azure AD B2C if integrated) [cite: 605]
        # Checks if a user already exists in the users table with this social ID or associated email. [cite: 606]
        # For this example, we assume token is valid and gives us the name
        # In a real app, verify token with Google/Facebook API and extract email/social ID.
        for existing_user in fake_users_db.values():
            if existing_user.name == request.name and existing_user.provider == request.method:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={"error": "User already exists with this social account"}
                )
        user = UserInDB(
            id=user_id,
            email=None, # Email might be nullable for social logins [cite: 673]
            password_hash=None, # password_hash is NULLABLE for social logins [cite: 674]
            name=request.name,
            provider=request.method, # [cite: 676]
            created_at=now,
            updated_at=now
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid registration method"
        )

    fake_users_db[user_id] = user
    if user.email:
        fake_emails_index[user.email] = user_id

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    # Upon successful registration, a JSON Web Token (JWT) is issued [cite: 594]
    access_token = create_access_token(
        data={"user_id": user.id, "sub": user.id}, # "sub" is common practice for subject
        expires_delta=access_token_expires,
    )
    logger.info(f"User registered and token issued: {user.id}")

    return RegisterResponse(
        token=access_token,
        user={"id": user.id, "email": user.email if user.email else ""}
    )

@app.post("/auth_service/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
async def login(request: Union[LoginRequestEmail, LoginRequestSocial]):
    user: Optional[UserInDB] = None

    if request.method == "email":
        user_id = fake_emails_index.get(request.email)
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Authentication failed"}
            )
        user = fake_users_db.get(user_id)
        # Validates the password against security policies [cite: 603]
        if not user or not user.password_hash or not verify_password(request.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Authentication failed"}
            )
    elif request.method in ["google", "facebook"]:
        # Verifies the provided oauth_token with the respective social identity provider [cite: 605]
        # For simplicity, we'll try to find a user by provider and a simulated "token"
        found_user = None
        for u in fake_users_db.values():
            if u.provider == request.method and u.id == request.token: # Simplified check for demo
                found_user = u
                break
        if not found_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Authentication failed"}
            )
        user = found_user
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "Invalid login method"}
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"user_id": user.id, "sub": user.id},
        expires_delta=access_token_expires,
    )
    logger.info(f"User logged in and token issued: {user.id}")

    return LoginResponse(
        token=access_token,
        user={"id": user.id, "email": user.email if user.email else ""}
    )

@app.put("/auth_service/update", response_model=UpdateResponse, status_code=status.HTTP_200_OK)
async def update_user(request: UpdateRequest, current_user: UserInDB = Depends(get_current_user)):
    user_to_update = fake_users_db.get(current_user.id) # Retrieve user's current record

    updated = False
    now = datetime.utcnow()

    # Email Update Logic [cite: 1037]
    if request.email is not None:
        if request.email != user_to_update.email:
            # Check if the new email is already in use by another user [cite: 853]
            if fake_emails_index.get(request.email) and fake_emails_index[request.email] != user_to_update.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={"error": "The provided new email is already in use by another user."}
                )
            # Update email in the users table [cite: 853]
            if user_to_update.email: # Remove old email from index if it existed
                del fake_emails_index[user_to_update.email]
            user_to_update.email = request.email
            fake_emails_index[user_to_update.email] = user_to_update.id
            updated = True
            logger.info(f"User {user_to_update.id} email updated to {request.email}")

    # Password Update Logic [cite: 1037]
    if request.new_password is not None:
        if request.current_password is None: # current_password is required if new_password is provided [cite: 936]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "current_password is required to update the password"}
            )
        # Validates the current password [cite: 936]
        if not user_to_update.password_hash or not verify_password(request.current_password, user_to_update.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Current password is incorrect."}
            )
        # In a real app, validate new_password against security policies [cite: 597]
        user_to_update.password_hash = get_password_hash(request.new_password)
        updated = True
        logger.info(f"User {user_to_update.id} password updated.")

    if updated:
        user_to_update.updated_at = now # Update updated_at timestamp [cite: 678]
        fake_users_db[user_to_update.id] = user_to_update # Ensure the updated user is saved back
        return UpdateResponse(status="updated", message="Email and/or password updated successfully.") [cite: 854]
    else:
        return UpdateResponse(status="not modified", message="No changes requested or applied.")

# --- Placeholder for /users/me (as in original code, but not directly from auth_service doc) ---
@app.get("/users/me")
async def read_users_me(current_user: UserInDB = Depends(get_current_user)):
    # The user_id is extracted from the validated JWT [cite: 1064]
    return {"user_id": current_user.id, "email": current_user.email, "name": current_user.name, "provider": current_user.provider}

# Removed the original '/token' endpoint as the documentation implies auth_service/login directly issues the token.

# Main execution for local development
if __name__ == "__main__":
    import uvicorn
    # Example user for testing purposes
    test_user_id = "testuser123"
    test_user_email = "test@example.com"
    test_password_hash = get_password_hash("testpassword123")
    fake_users_db[test_user_id] = UserInDB(
        id=test_user_id,
        email=test_user_email,
        password_hash=test_password_hash,
        name="Test User",
        provider="email",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    fake_emails_index[test_user_email] = test_user_id
    logger.info(f"Added test user: {test_user_email} with ID: {test_user_id}")

    uvicorn.run(app, host="0.0.0.0", port=8001)