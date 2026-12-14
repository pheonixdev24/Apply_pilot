from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.profile import ProfileIn, ProfileOut
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileOut | None)
def read_profile(db: Session = Depends(get_db)):
    return profile_service.get_profile(db)


@router.put("", response_model=ProfileOut)
def update_profile(data: ProfileIn, db: Session = Depends(get_db)):
    return profile_service.save_profile(db, data)


@router.post("/confirm", response_model=ProfileOut)
def confirm_profile(db: Session = Depends(get_db)):
    profile = profile_service.get_profile(db)
    if profile is None:
        raise HTTPException(status_code=404, detail="No profile has been saved yet.")
    problems = profile_service.confirmation_problems(profile)
    if problems:
        raise HTTPException(status_code=422, detail=problems)
    return profile_service.confirm_profile(db, profile)


@router.delete("", status_code=204)
def delete_profile(db: Session = Depends(get_db)):
    profile_service.delete_profile_data(db)
    return Response(status_code=204)
