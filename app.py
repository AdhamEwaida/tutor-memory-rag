"""Demo-only stateless HTTP boundary. The browser owns the synthetic practice log."""
import os
from typing import Literal, Annotated

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, StringConstraints

from tutor.data import ROOT, Fixtures, SKILLS
from tutor import bedrock
from tutor.assessment import inspect_answer, replay, summarize
from tutor.search import recommend, recall
from tutor.coach import ask, generate, voice_brief, context

app = FastAPI(title="Recall · Tutor Memory", version="1.0")
data = Fixtures()
Answer = Annotated[str, StringConstraints(strip_whitespace=True,min_length=2,max_length=400)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner: str = Field(max_length=20)
    lesson: str = Field(max_length=10)
    answers: list[Answer] = Field(min_length=3,max_length=3)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    learner: str = Field(max_length=20)
    history: list[Record] = Field(default_factory=list,max_length=25)
    topic: str = Field(default="",max_length=160)
    action: Literal["plan","ask","turn","review","brief"]="plan"
    lesson: str = Field(default="",max_length=10)
    text: str = Field(default="",max_length=400)
    index: int = Field(default=0,ge=0,le=2)
    answers: list[Answer] = Field(default_factory=list,max_length=3)


@app.middleware("http")
async def headers(request: Request, call_next):
    if int(request.headers.get("content-length","0"))>150000:
        return JSONResponse({"detail":"Request too large"},413)
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
                             "Referrer-Policy":"no-referrer","Content-Security-Policy":
                             "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"})
    return response


@app.get("/")
def home():
    return FileResponse(ROOT/"public/index.html")


@app.get("/api/demo")
def demo(x_recall_access: Annotated[str | None, Header()] = None):
    return {"learners": data.directory(), "skills": SKILLS,
        "lessonCount": len(data.lessons),
        "bedrock_configured": bedrock.configured(),
        "bedrock_authorized": bedrock.authorized(x_recall_access),
            "local_model":bool(os.getenv("TUTOR_OLLAMA_MODEL") and not os.getenv("VERCEL"))}


@app.post("/api/tutor")
def tutor(
    a: Action,
    x_recall_access: Annotated[str | None, Header()] = None,
    x_vercel_oidc_token: Annotated[str | None, Header(include_in_schema=False)] = None,
):
    try:
        person, lessons = data.scope(a.learner)
        replay(person,lessons,[rec.model_dump() for rec in a.history])
        plan = recommend(person,lessons,a.topic)
        if a.action=="plan":
            return {"profile":person,**plan}
        selected=next((l for l in lessons if l["id"]==a.lesson),None)
        if not selected:
            raise ValueError("Choose an available lesson.")
        if a.action=="brief":
            return {"context":voice_brief(person,selected,recall(person,a.topic,selected))}
        if a.action=="review":
            summary=summarize(selected,a.answers)
            replay_record = {"owner":person["id"],"lesson":a.lesson,"answers":a.answers}
            person["sessions"].append({"id":f"Practice {len(a.history)+1}", **summary})
            return {"record":replay_record,"summary":summary,
                    "before":plan,"after":recommend(person, lessons)}
        text=a.text.strip()
        if len(text)<2:
            raise ValueError("Enter at least two characters.")
        if a.action=="ask":
            return ask(person, lessons, selected, text, bedrock.authorized(x_recall_access),
                       oidc_token=x_vercel_oidc_token)
        memory=recall(person,text,selected)[:1]
        evidence=context(person,selected,memory)
        check=inspect_answer(selected["skill"],text)
        prompt, example = selected["steps"][a.index]
        evidence.update({"prompt":prompt,"answer":text,"check":check,"example":example})
        fallback=check["feedback"]+(" Try “"+example+"”" if not check["hit"] else "")
        return {**generate(evidence, fallback, bedrock.authorized(x_recall_access),
                           oidc_token=x_vercel_oidc_token), "check":check,"evidence":evidence,
                "sources":[selected["id"]]+[r["id"] for r in memory]}
    except ValueError as error:
        raise HTTPException(422,str(error)) from error


app.mount("/static",StaticFiles(directory=ROOT/"public"),name="static")
