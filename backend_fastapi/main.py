
import os
from datetime import date, datetime
from typing import List, Optional, Literal

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, ForeignKey, Date
from sqlalchemy.orm import sessionmaker, declarative_base, relationship, Session
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./tiioscar.db")
ALLOW_ORIGINS = [o.strip() for o in os.getenv("ALLOW_ORIGINS","http://localhost:8501").split(",") if o.strip()]

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, echo=False, future=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

class Settings(Base):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    company_name = Column(String)
    cnpj = Column(String)
    address = Column(String)
    phone = Column(String)
    email = Column(String)
    city = Column(String)
    state = Column(String)

class Client(Base):
    __tablename__ = "clients"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    cpf_cnpj = Column(String)
    phone = Column(String)
    address = Column(Text)
    carro_ano = Column(String)
    placa = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, ForeignKey("clients.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    service_date = Column(Date)
    vehicle = Column(String)
    plate = Column(String)
    km = Column(String)
    complaint = Column(Text)
    observations = Column(Text)
    status = Column(String, default="Aberta")
    mechanic = Column(String)
    total = Column(Float, default=0.0)
    client = relationship("Client")
    items = relationship("OrderItem", cascade="all, delete-orphan")
    payments = relationship("Payment", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    item_type = Column(String)   # Serviço/Peça
    description = Column(Text)
    quantity = Column(Float)
    unit_price = Column(Float)

class Finance(Base):
    __tablename__ = "finance"
    id = Column(Integer, primary_key=True, autoincrement=True)
    dt = Column(Date)
    kind = Column(String)  # Receita/Despesa
    category = Column(String)
    description = Column(Text)
    amount = Column(Float)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)

class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    dt = Column(Date)
    amount = Column(Float)
    method = Column(String)
    obs = Column(Text)

Base.metadata.create_all(bind=engine)
with SessionLocal() as s:
    if s.query(Settings).count()==0:
        s.add(Settings(id=1, company_name="TIIOS CAR"))
        s.commit()

# --------- Schemas ---------
class SettingsIn(BaseModel):
    company_name: Optional[str]=None
    cnpj: Optional[str]=None
    address: Optional[str]=None
    phone: Optional[str]=None
    email: Optional[str]=None
    city: Optional[str]=None
    state: Optional[str]=None
class SettingsOut(SettingsIn):
    id:int

class ClientIn(BaseModel):
    name:str
    cpf_cnpj:Optional[str]=None
    phone:Optional[str]=None
    address:Optional[str]=None
    carro_ano:Optional[str]=None
    placa:Optional[str]=None
class ClientOut(ClientIn):
    id:int

class OrderItemIn(BaseModel):
    item_type: Literal["Serviço","Peça"]="Serviço"
    description:str
    quantity:float=1.0
    unit_price:float=0.0

class OrderIn(BaseModel):
    client_id:int
    service_date:Optional[date]=None
    vehicle:Optional[str]=None
    plate:Optional[str]=None
    km:Optional[str]=None
    complaint:Optional[str]=None
    observations:Optional[str]=None
    status:Optional[str]="Aberta"
    mechanic:Optional[str]=None
    items: List[OrderItemIn] = []

class OrderOut(BaseModel):
    id:int
    client_id:int
    created_at:datetime
    service_date:Optional[date]=None
    vehicle:Optional[str]=None
    plate:Optional[str]=None
    km:Optional[str]=None
    complaint:Optional[str]=None
    observations:Optional[str]=None
    status:Optional[str]=None
    mechanic:Optional[str]=None
    total:float
    client_name: Optional[str] = None

class PaymentIn(BaseModel):
    order_id:int
    dt:date
    amount:float
    method:str
    obs:Optional[str]=None

class FinanceIn(BaseModel):
    dt:date
    kind: Literal["Receita","Despesa"]
    category: Optional[str]=None
    description: Optional[str]=None
    amount: float
    order_id: Optional[int]=None

app = FastAPI(title="TIIOSCAR API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=ALLOW_ORIGINS or ["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ----- Settings -----
@app.get("/settings", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db)):
    s = db.get(Settings, 1)
    return SettingsOut(id=1, **{k:getattr(s,k) for k in ["company_name","cnpj","address","phone","email","city","state"]})

@app.put("/settings", response_model=SettingsOut)
def update_settings(payload: SettingsIn, db: Session = Depends(get_db)):
    s = db.get(Settings, 1)
    for k,v in payload.model_dump(exclude_unset=True).items():
        setattr(s,k,v)
    db.commit()
    return SettingsOut(id=1, **{k:getattr(s,k) for k in ["company_name","cnpj","address","phone","email","city","state"]})

# ----- Clients -----
@app.post("/clients", response_model=ClientOut)
def create_client(payload: ClientIn, db: Session = Depends(get_db)):
    c = Client(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return ClientOut(id=c.id, **payload.model_dump())

@app.get("/clients", response_model=List[ClientOut])
def list_clients(q: Optional[str]=None, db: Session = Depends(get_db)):
    qry = db.query(Client)
    if q:
        like = f"%{q}%"
        qry = qry.filter((Client.name.ilike(like)) | (Client.phone.ilike(like)))
    items = qry.order_by(Client.id.desc()).all()
    return [ClientOut(id=i.id, name=i.name, cpf_cnpj=i.cpf_cnpj, phone=i.phone, address=i.address, carro_ano=i.carro_ano, placa=i.placa) for i in items]

@app.put("/clients/{client_id}", response_model=ClientOut)
def update_client(client_id:int, payload:ClientIn, db: Session = Depends(get_db)):
    c = db.get(Client, client_id)
    if not c:
        raise HTTPException(404,"Cliente não encontrado")
    for k,v in payload.model_dump().items():
        setattr(c,k,v)
    db.commit()
    db.refresh(c)
    return ClientOut(id=c.id, name=c.name, cpf_cnpj=c.cpf_cnpj, phone=c.phone, address=c.address, carro_ano=c.carro_ano, placa=c.placa)

# ----- Orders -----
@app.post("/orders", response_model=OrderOut)
def create_order(payload: OrderIn, db: Session = Depends(get_db)):
    o = Order(
        client_id=payload.client_id,
        service_date=payload.service_date,
        vehicle=payload.vehicle,
        plate=payload.plate,
        km=payload.km,
        complaint=payload.complaint,
        observations=payload.observations,
        status=payload.status or "Aberta",
        mechanic=payload.mechanic,
        total=0.0,
    )
    db.add(o)
    db.flush()
    total = 0.0
    for it in payload.items:
        t = (it.quantity or 0.0) * (it.unit_price or 0.0)
        total += t
        db.add(OrderItem(order_id=o.id, item_type=it.item_type, description=it.description, quantity=it.quantity, unit_price=it.unit_price))
    o.total = total
    db.commit()
    db.refresh(o)
    client_name = db.get(Client, o.client_id).name if o.client_id else None
    return OrderOut(
        id=o.id, client_id=o.client_id, created_at=o.created_at, service_date=o.service_date,
        vehicle=o.vehicle, plate=o.plate, km=o.km, complaint=o.complaint, observations=o.observations,
        status=o.status, mechanic=o.mechanic, total=o.total, client_name=client_name
    )

@app.get("/orders", response_model=List[OrderOut])
def list_orders(db: Session = Depends(get_db)):
    items = db.query(Order).order_by(Order.id.desc()).all()
    out: List[OrderOut] = []
    for o in items:
        out.append(OrderOut(
            id=o.id, client_id=o.client_id, created_at=o.created_at, service_date=o.service_date,
            vehicle=o.vehicle, plate=o.plate, km=o.km, complaint=o.complaint, observations=o.observations,
            status=o.status, mechanic=o.mechanic, total=o.total, client_name=(o.client.name if o.client else None)
        ))
    return out

@app.get("/orders/{order_id}")
def get_order(order_id:int, db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404,"OS não encontrada")
    items = db.query(OrderItem).filter(OrderItem.order_id==order_id).all()
    client = db.get(Client, o.client_id)
    return {
        "order":{
            "id":o.id,"client_id":o.client_id,"service_date":o.service_date.isoformat() if o.service_date else None,
            "vehicle":o.vehicle,"plate":o.plate,"km":o.km,"complaint":o.complaint,"observations":o.observations,
            "status":o.status,"mechanic":o.mechanic,"total":o.total,"created_at":o.created_at.isoformat()
        },
        "client":{
            "id":client.id,"name":client.name,"cpf_cnpj":client.cpf_cnpj,"phone":client.phone,"address":client.address,
            "carro_ano":client.carro_ano,"placa":client.placa
        } if client else None,
        "items":[{"id":it.id,"item_type":it.item_type,"description":it.description,"quantity":it.quantity,"unit_price":it.unit_price} for it in items]
    }

@app.put("/orders/{order_id}")
def update_order(order_id:int, payload:OrderIn, db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404,"OS não encontrada")
    for k in ["client_id","service_date","vehicle","plate","km","complaint","observations","status","mechanic"]:
        v = getattr(payload, k)
        if v is not None:
            setattr(o, k, v)
    # Recria itens para simplificar
    db.query(OrderItem).filter(OrderItem.order_id==order_id).delete()
    total = 0.0
    for it in payload.items:
        t = (it.quantity or 0.0) * (it.unit_price or 0.0)
        total += t
        db.add(OrderItem(order_id=order_id, item_type=it.item_type, description=it.description, quantity=it.quantity, unit_price=it.unit_price))
    o.total = total
    db.commit()
    return {"ok":True, "total": total}

@app.delete("/orders/{order_id}")
def delete_order(order_id:int, db: Session = Depends(get_db)):
    db.query(OrderItem).filter(OrderItem.order_id==order_id).delete()
    db.query(Payment).filter(Payment.order_id==order_id).delete()
    db.query(Finance).filter(Finance.order_id==order_id).delete()
    o = db.get(Order, order_id)
    if o:
        db.delete(o)
    db.commit()
    return {"ok":True}

# ----- Payments & Finance -----
@app.get("/payments/{order_id}")
def list_payments(order_id:int, db: Session = Depends(get_db)):
    items = db.query(Payment).filter(Payment.order_id==order_id).order_by(Payment.dt).all()
    return [{"id":p.id,"dt":p.dt.isoformat(),"amount":p.amount,"method":p.method,"obs":p.obs} for p in items]

@app.post("/payments")
def create_payment(payload:PaymentIn, db: Session = Depends(get_db)):
    p = Payment(**payload.model_dump())
    db.add(p)
    # espelha no financeiro (Receita) vinculada à OS
    ord_obj = db.get(Order, payload.order_id)
    client = db.get(Client, ord_obj.client_id) if ord_obj else None
    desc = f"Pagamento OS #{payload.order_id} - {client.name if client else ''} ({payload.method})"
    db.add(Finance(dt=payload.dt, kind="Receita", category="Recebimento OS",
                   description=desc, amount=payload.amount, order_id=payload.order_id))
    db.commit()
    return {"ok":True, "id": p.id}

@app.get("/finance")
def list_finance(kind: Optional[str]=None, order_id: Optional[int]=None, page:int=1, page_size:int=50, db: Session = Depends(get_db)):
    qry = db.query(Finance)
    if kind in ("Receita","Despesa"):
        qry = qry.filter(Finance.kind==kind)
    if order_id:
        qry = qry.filter(Finance.order_id==order_id)
    total = qry.count()
    items = qry.order_by(Finance.dt.desc(), Finance.id.desc()).offset((page-1)*page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items":[{"id":f.id,"dt":f.dt.isoformat(),"kind":f.kind,"category":f.category,"description":f.description,"amount":f.amount,"order_id":f.order_id} for f in items]
    }

@app.post("/finance")
def create_finance(payload:FinanceIn, db: Session = Depends(get_db)):
    f = Finance(**payload.model_dump())
    db.add(f)
    db.commit()
    db.refresh(f)
    return {"ok":True, "id": f.id}

@app.put("/finance/{fid}")
def update_finance(fid:int, payload:FinanceIn, db: Session = Depends(get_db)):
    f = db.get(Finance, fid)
    if not f:
        raise HTTPException(404,"Lançamento não encontrado")
    for k,v in payload.model_dump().items():
        setattr(f,k,v)
    db.commit()
    return {"ok":True}

@app.delete("/finance/{fid}")
def delete_finance(fid:int, db: Session = Depends(get_db)):
    f = db.get(Finance, fid)
    if not f:
        raise HTTPException(404,"Lançamento não encontrado")
    db.delete(f)
    db.commit()
    return {"ok":True}

@app.get("/finance/summary/os/{order_id}")
def os_summary(order_id:int, db: Session = Depends(get_db)):
    items = db.query(Finance).filter(Finance.order_id==order_id).all()
    rec = sum(i.amount for i in items if i.kind=="Receita")
    des = sum(i.amount for i in items if i.kind=="Despesa")
    return {"order_id":order_id,"receita":rec,"despesa":des,"lucro":rec-des}

