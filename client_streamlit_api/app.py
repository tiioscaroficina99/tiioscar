
import os, pathlib, requests, pandas as pd
from datetime import date, datetime
import streamlit as st
from fpdf import FPDF
from dotenv import load_dotenv

load_dotenv()
BACKEND = os.getenv("BACKEND_URL","http://localhost:8000")

def get_json(path, **params):
    r = requests.get(f"{BACKEND}{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()
def post_json(path, payload):
    r = requests.post(f"{BACKEND}{path}", json=payload, timeout=30)
    r.raise_for_status()
    return r.json()
def put_json(path, payload):
    r = requests.put(f"{BACKEND}{path}", json=payload, timeout=30)
    r.raise_for_status()
    return r.json()
def delete(path):
    r = requests.delete(f"{BACKEND}{path}", timeout=30)
    r.raise_for_status()
    return r.json()
def money(v):
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except:
        return "R$ 0,00"

st.set_page_config(page_title="TIIOS CAR (API)", page_icon="🛠️", layout="wide")

# ----------- PDF helpers -----------
def _find_logo():
    app_dir = pathlib.Path(__file__).parent
    for n in ("logo.png","Logo.png","logo.jpg","logo.jpeg"):
        p = app_dir/n
        if p.exists():
            return p
    return None
LOGO_PATH = _find_logo()

class PDF(FPDF):
    def header(self):
        self.set_left_margin(15); self.set_right_margin(15)
        if LOGO_PATH:
            try:
                self.image(str(LOGO_PATH), x=(self.w-40)/2, y=10, w=40)
                self.set_y(50)
            except:
                self.set_y(15)
        else:
            self.set_y(15)
    def footer(self):
        try:
            s = get_json("/settings")
        except Exception:
            s = {}
        self.set_y(-22)
        try:
            if LOGO_PATH:
                self.image(str(LOGO_PATH), x=self.l_margin, y=self.get_y()+2, w=10)
        except:
            pass
        self.set_font("Helvetica","I",8)
        parts=[]
        if s.get("company_name"): parts.append(str(s.get("company_name")))
        addr = s.get("address") or ""
        cs = " / ".join([v for v in [(s.get("city") or ""), (s.get("state") or "")] if v])
        if addr and cs: parts.append(f"{addr} - {cs}")
        elif addr: parts.append(addr)
        elif cs: parts.append(cs)
        if s.get("phone"): parts.append(f"Tel: {s.get('phone')}")
        txt = "  |  ".join(parts)
        if txt:
            self.cell(0,5,txt, new_x="LMARGIN", new_y="NEXT", align="C")
        self.cell(0,6,f"Pagina {self.page_no()}", align="C")

def _pdf_bytes(pdf):
    out = pdf.output(dest="S")
    return out if isinstance(out, bytes) else (bytes(out) if isinstance(out, bytearray) else str(out).encode("latin1","ignore"))

def draw_title(pdf, title):
    pdf.set_auto_page_break(True,15)
    pdf.add_page()
    pdf.set_font("Helvetica","B",14)
    pdf.cell(0,10,title, ln=1, align="C")
    pdf.ln(2)
def mc(pdf, text, h=6):
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.w-pdf.l_margin-pdf.r_margin, h, text)

def pdf_os(order_detail):
    o = order_detail["order"]; c = order_detail["client"]; items = order_detail["items"]
    pdf = PDF(); draw_title(pdf, "ORDEM DE SERVICO - DETALHADA")
    pdf.set_font("Helvetica","",11)
    mc(pdf, f"Cliente: {c['name']}  |  Telefone: {c.get('phone','')}".strip())
    mc(pdf, f"Veiculo: {o.get('vehicle','')}  |  Placa: {o.get('plate','')}  |  KM: {o.get('km','')}")
    mc(pdf, f"CPF/CNPJ: {c.get('cpf_cnpj','')}  |  Endereco: {c.get('address','')}")
    pdf.ln(2); pdf.set_font("Helvetica","B",11); pdf.cell(0,8,"Descricao do problema (queixa):", ln=1)
    pdf.set_font("Helvetica","",11); mc(pdf, o.get("complaint","") or "-")
    pdf.ln(1); pdf.set_font("Helvetica","B",11); pdf.cell(0,8,"Diagnostico / Observacoes:", ln=1)
    pdf.set_font("Helvetica","",11); mc(pdf, o.get("observations","") or "-")
    pdf.ln(2); pdf.set_font("Helvetica","B",11); pdf.cell(0,8,"Itens (Servicos e Pecas):", ln=1)
    pdf.set_font("Helvetica","",10)
    # table header
    pdf.set_fill_color(230,230,230)
    pdf.cell(100,8,"Descricao", border=1, align="L", fill=True)
    pdf.cell(25,8,"Qtde", border=1, align="C", fill=True)
    pdf.cell(30,8,"Valor", border=1, align="R", fill=True)
    pdf.cell(30,8,"Total", border=1, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
    total=0.0
    for it in items:
        qt = float(it.get("quantity") or 0.0); up = float(it.get("unit_price") or 0.0); tt = qt*up; total+=tt
        desc = f"[{it.get('item_type','Serviço')}] {it.get('description','')}"
        pdf.cell(100,8,desc[:70], border=1, align="L")
        pdf.cell(25,8,("{:.2f}".format(qt)).replace(".",","), border=1, align="C")
        pdf.cell(30,8,("{:.2f}".format(up)).replace(".",","), border=1, align="R")
        pdf.cell(30,8,("{:.2f}".format(tt)).replace(".",","), border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica","B",11)
    pdf.cell(155,8,"TOTAL", border=1, align="R")
    pdf.cell(30,8,("{:.2f}".format(total)).replace(".",","), border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    return _pdf_bytes(pdf)

def pdf_recibo(order_detail, include_warranty: bool):
    o = order_detail["order"]; c = order_detail["client"]
    pays = requests.get(f"{BACKEND}/payments/{o['id']}", timeout=30).json()
    tot = float(o.get("total") or 0.0); pago = sum(float(p["amount"]) for p in pays) if pays else 0.0
    saldo = max(0.0, tot - pago)

    pdf = PDF(); draw_title(pdf, "RECIBO DE PAGAMENTO")
    pdf.set_font("Helvetica","B",12)
    pdf.cell(0,8,"Dados do Cliente", ln=1, align="C")
    pdf.set_font("Helvetica","",11)
    mc(pdf, f"Nome: {c['name']}")
    mc(pdf, f"Veiculo: {o.get('vehicle','')}  |  Placa: {o.get('plate','')}")
    pdf.ln(2); pdf.set_font("Helvetica","B",12); pdf.cell(0,8,"Servico Executado / Diagnostico", ln=1, align="L")
    pdf.set_font("Helvetica","",11); mc(pdf, o.get("observations","") or o.get("complaint","") or "-")
    pdf.ln(4); pdf.set_font("Helvetica","",11)
    mc(pdf, f"Valor total da OS: {money(tot)}")
    mc(pdf, f"Total pago ate o momento: {money(pago)}")
    mc(pdf, f"Saldo a pagar: {money(saldo)}")

    if include_warranty:
        pdf.ln(3); pdf.set_font("Helvetica","B",12); pdf.cell(0,8,"Termo de Garantia (30 dias)", ln=1, align="L")
        pdf.set_font("Helvetica","",10)
        txt = ("Garantia exclusiva sobre o SERVICO executado, pelo prazo de 30 dias a partir da data da entrega. "
               "Esta garantia NAO cobre pecas e/ou danos decorrentes de mau uso, desgaste natural ou intervencoes de terceiros. "
               "Qualquer ajuste devera ser previamente agendado e executado na oficina.")
        mc(pdf, txt)

    pdf.ln(10); pdf.set_font("Helvetica","",11)
    mc(pdf, "Assinatura do cliente: ________________________________")
    mc(pdf, f"Data: {date.today().strftime('%d/%m/%Y')}")
    return _pdf_bytes(pdf)

with st.sidebar:
    st.header("Menu")
    page = st.radio("Ir para:", ["Clientes","Ordens de Serviço","Financeiro","Documentos / PDFs","Configurações"])

# ------------- Páginas -------------
if page=="Clientes":
    st.subheader("Clientes")
    with st.form("new_client", clear_on_submit=True):
        c1,c2=st.columns(2)
        with c1:
            name=st.text_input("Nome*",""); phone=st.text_input("Telefone",""); carro_ano=st.text_input("Carro e Ano","")
        with c2:
            placa=st.text_input("Placa",""); address=st.text_area("Endereço",""); cpf_cnpj=st.text_input("CPF/CNPJ","")
        if st.form_submit_button("Cadastrar"):
            if not name.strip():
                st.error("Nome é obrigatório.")
            else:
                post_json("/clients", dict(name=name.strip(), phone=phone, carro_ano=carro_ano, placa=placa, address=address, cpf_cnpj=cpf_cnpj))
                st.success("Cliente cadastrado!")
    q=st.text_input("Pesquisar:","")
    lst=get_json("/clients", q=q or None)
    df=pd.DataFrame(lst) if lst else pd.DataFrame()
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        sel=st.selectbox("Editar", df["id"].tolist(), format_func=lambda i: df.set_index("id").loc[i,"name"])
        cli=df.set_index("id").loc[sel].to_dict()
        with st.form("edit_client", clear_on_submit=False):
            c1,c2=st.columns(2)
            with c1:
                name=st.text_input("Nome*",cli.get("name","")); phone=st.text_input("Telefone",cli.get("phone","")); carro_ano=st.text_input("Carro e Ano",cli.get("carro_ano",""))
            with c2:
                placa=st.text_input("Placa",cli.get("placa","")); address=st.text_area("Endereço",cli.get("address","")); cpf_cnpj=st.text_input("CPF/CNPJ",cli.get("cpf_cnpj",""))
            if st.form_submit_button("Salvar alterações"):
                put_json(f"/clients/{sel}", dict(name=name, phone=phone, carro_ano=carro_ano, placa=placa, address=address, cpf_cnpj=cpf_cnpj))
                st.success("Cliente atualizado!")

elif page=="Ordens de Serviço":
    st.subheader("Nova OS")
    clients=get_json("/clients")
    if not clients:
        st.info("Cadastre clientes primeiro.")
    else:
        with st.form("new_os", clear_on_submit=True):
            cmap={c["name"]:c["id"] for c in clients}; cname=st.selectbox("Cliente", list(cmap.keys()))
            c1,c2,c3=st.columns(3)
            with c1: vehicle=st.text_input("Veículo (modelo/ano)","")
            with c2: plate=st.text_input("Placa","")
            with c3: km=st.text_input("KM","")
            mechanic=st.text_input("Mecânico responsável","")
            complaint=st.text_area("Descrição (queixa/solicitação)","")
            observations=st.text_area("Diagnóstico/Observações","")
            import pandas as _pd
            if "itens_df" not in st.session_state:
                st.session_state.itens_df=_pd.DataFrame([{"Tipo":"Serviço","Descrição":"","Qtde":1.0,"Valor":0.0}])
            itens_df=st.data_editor(st.session_state.itens_df, num_rows="dynamic", use_container_width=True,
                column_config={"Tipo":st.column_config.SelectboxColumn(options=["Serviço","Peça"]),
                               "Descrição":st.column_config.TextColumn(),
                               "Qtde":st.column_config.NumberColumn(step=1, format="%.2f"),
                               "Valor":st.column_config.NumberColumn(step=10.0, format="%.2f")})
            if st.form_submit_button("Salvar OS"):
                items=[{"item_type": r.get("Tipo") or "Serviço", "description": r.get("Descrição") or "", "quantity": float(r.get("Qtde") or 0), "unit_price": float(r.get("Valor") or 0)} for _,r in itens_df.iterrows() if (r.get("Descrição") or "").strip()]
                post_json("/orders", dict(client_id=cmap[cname], vehicle=vehicle, plate=plate, km=km, complaint=complaint, observations=observations, mechanic=mechanic, items=items))
                st.session_state.itens_df=_pd.DataFrame([{"Tipo":"Serviço","Descrição":"","Qtde":1.0,"Valor":0.0}])
                st.success("OS criada!")

    lst = get_json("/orders")
    df = pd.DataFrame(lst) if lst else pd.DataFrame()
    if not df.empty:
        sel_os = st.selectbox("Selecionar OS", df["id"].tolist(), format_func=lambda i: "OS #"+str(i)+" - "+(df.set_index("id").loc[i,"client_name"] or ""))
        os_detail = get_json(f"/orders/{sel_os}")
        total_os = os_detail["order"]["total"] or 0.0
        st.info(f"Total da OS: {money(total_os)}")

        st.markdown("### Pagamentos")
        pays = pd.DataFrame(get_json(f"/payments/{sel_os}"))
        st.dataframe(pays, use_container_width=True, hide_index=True)
        tot_pago = float(pays["amount"].sum()) if not pays.empty else 0.0
        saldo = max(0.0, float(total_os - tot_pago))
        st.success(f"Total pago: {money(tot_pago)} | Saldo a pagar: {money(saldo)}")

        with st.form("pay_form", clear_on_submit=True):
            c1,c2,c3=st.columns(3)
            with c1: dtp=st.date_input("Data", value=date.today())
            with c2: method=st.selectbox("Forma",["Dinheiro","Pix","Cartão","Transferência","Boleto","Outros"])
            with c3: valor=st.number_input("Valor", min_value=0.0, step=10.0, value=saldo if saldo>0 else 0.0)
            obs=st.text_input("Observação","")
            if st.form_submit_button("Registrar pagamento") and valor>0:
                post_json("/payments", dict(order_id=int(sel_os), dt=dtp.isoformat(), amount=float(valor), method=method, obs=obs))
                st.success("Pagamento registrado!")

        st.markdown("### Despesas da OS")
        with st.form("desp_form", clear_on_submit=True):
            c1,c2,c3=st.columns(3)
            with c1: dtd=st.date_input("Data",value=date.today())
            with c2: catd=st.text_input("Categoria","Peças")
            with c3: vald=st.number_input("Valor (R$)",min_value=0.0,step=10.0,value=0.0)
            descd=st.text_input("Descrição","")
            if st.form_submit_button("Adicionar despesa") and vald>0:
                post_json("/finance", dict(dt=dtd.isoformat(), kind="Despesa", category=catd, description=f"OS #{sel_os} - {descd}", amount=float(vald), order_id=int(sel_os)))
                st.success("Despesa adicionada!")

        # Alterar status rapidamente
        st.markdown("### Status da OS")
        status_opt = ["Aberta","Em andamento","Concluida","Entregue"]
        new_st = st.selectbox("Status", options=status_opt, index=(status_opt.index(os_detail["order"]["status"]) if os_detail["order"]["status"] in status_opt else 0))
        if st.button("Salvar status"):
            payload = os_detail["order"].copy()
            payload["status"]=new_st
            items_payload=[{"item_type": it["item_type"], "description": it["description"], "quantity": it["quantity"], "unit_price": it["unit_price"]} for it in os_detail["items"]]
            payload2={"client_id":payload["client_id"],"service_date":payload["service_date"],"vehicle":payload["vehicle"],"plate":payload["plate"],"km":payload["km"],
                      "complaint":payload["complaint"],"observations":payload["observations"],"status":payload["status"],"mechanic":payload["mechanic"],"items":items_payload}
            put_json(f"/orders/{sel_os}", payload2)
            st.success("Status atualizado.")

        # Excluir OS
        st.markdown("### Excluir OS")
        confirm = st.checkbox("Confirmo a exclusão desta OS")
        if st.button("Excluir definitivamente"):
            if confirm:
                delete(f"/orders/{sel_os}")
                st.success("OS excluída.")
            else:
                st.error("Marque a confirmação para excluir.")

elif page=="Financeiro":
    st.subheader("Lançamentos")
    with st.form("add_fin", clear_on_submit=True):
        c1,c2,c3=st.columns(3)
        with c1: dt=st.date_input("Data", value=date.today()); kind=st.selectbox("Tipo",["Receita","Despesa"])
        with c2: category=st.text_input("Categoria",""); amount=st.number_input("Valor",min_value=0.0,step=10.0)
        with c3: description=st.text_input("Descrição","")
        orders = get_json("/orders"); os_list = ["(sem OS)"]+[str(i["id"]) for i in (orders or [])]
        link_os = st.selectbox("Vincular OS (opcional)", os_list)
        if st.form_submit_button("Adicionar lançamento"):
            oid=None if link_os=="(sem OS)" else int(link_os)
            post_json("/finance", dict(dt=dt.isoformat(), kind=kind, category=category, description=description, amount=float(amount), order_id=oid))
            st.success("Lançamento adicionado!")

    st.divider(); st.markdown("### Extrato")
    filtro=st.selectbox("Mostrar:",["Todos","Receitas","Despesas"],index=0)
    os_opt = st.selectbox("Filtrar por OS:", ["(todas)"]+[str(i["id"]) for i in (get_json("/orders") or [])])
    kind = None if filtro=="Todos" else ("Receita" if filtro=="Receitas" else "Despesa")
    order_filter = None if os_opt=="(todas)" else int(os_opt)

    page_num = st.session_state.get("extrato_page", 1)
    fin = get_json("/finance", kind=kind, order_id=order_filter, page=page_num, page_size=50)
    st.caption(f"Total: {fin['total']} | Página {fin['page']}")
    df = pd.DataFrame(fin["items"])
    st.dataframe(df, use_container_width=True, hide_index=True)
    colp1,colp2 = st.columns(2)
    with colp1:
        if st.button("◀️ Anterior") and fin["page"]>1:
            st.session_state.extrato_page = fin["page"]-1; st.rerun()
    with colp2:
        if st.button("Próxima ▶️") and fin["page"]*50 < fin["total"]:
            st.session_state.extrato_page = fin["page"]+1; st.rerun()

    if not df.empty:
        st.markdown("#### Editar / Excluir lançamento")
        sel_id = st.selectbox("Escolha o lançamento", df["id"].tolist(), index=0)
        reg = df.set_index("id").loc[sel_id].to_dict()
        with st.form("edit_fin", clear_on_submit=False):
            c1,c2,c3=st.columns(3)
            with c1:
                dt_e = st.date_input("Data", value=pd.to_datetime(reg["dt"]).date())
                kind_e = st.selectbox("Tipo", ["Receita","Despesa"], index=(0 if reg["kind"]=="Receita" else 1))
            with c2:
                category_e = st.text_input("Categoria", value=reg.get("category",""))
                amount_e = st.number_input("Valor", min_value=0.0, step=10.0, value=float(reg.get("amount",0.0)))
            with c3:
                description_e = st.text_input("Descrição", value=reg.get("description",""))
                orders = get_json("/orders"); os_list = ["(sem OS)"]+[str(i["id"]) for i in (orders or [])]
                oid = reg.get("order_id"); idx=0
                if oid is not None:
                    try:
                        if str(int(oid)) in os_list:
                            idx = os_list.index(str(int(oid)))
                    except:
                        idx=0
                link_os_e = st.selectbox("Vincular OS", os_list, index=idx)
            col1,col2 = st.columns(2)
            with col1:
                if st.form_submit_button("Salvar alterações"):
                    new_oid = None if link_os_e=="(sem OS)" else int(link_os_e)
                    put_json(f"/finance/{sel_id}", dict(dt=dt_e.isoformat(), kind=kind_e, category=category_e, description=description_e, amount=float(amount_e), order_id=new_oid))
                    st.success("Atualizado!")
            with col2:
                danger = st.checkbox("Confirmo excluir")
                if st.form_submit_button("Excluir definitivamente"):
                    if danger:
                        delete(f"/finance/{sel_id}"); st.success("Excluído!")
                    else:
                        st.error("Marque a confirmação para excluir.")

    st.divider(); st.markdown("### Relatorio mensal (PDF)")
    # Coleta todos os lançamentos (paginado)
    all_items=[]
    pg=1
    while True:
        chunk = get_json("/finance", page=pg, page_size=200)
        all_items += chunk["items"]
        if pg*200 >= chunk["total"] or not chunk["items"]:
            break
        pg += 1
    if all_items:
        df_all = pd.DataFrame(all_items)
        # Seleção de mês/ano
        df_all["dt"]=pd.to_datetime(df_all["dt"]).dt.date
        anos = sorted({d.year for d in df_all["dt"]}, reverse=True)
        ano = st.selectbox("Ano:", anos, index=0)
        meses = list(range(1,13))
        mes = st.selectbox("Mês:", meses, index=(date.today().month-1))
        df_m = df_all[(pd.to_datetime(df_all["dt"]).dt.year==ano) & (pd.to_datetime(df_all["dt"]).dt.month==mes)]
        rec = df_m[df_m["kind"]=="Receita"]["amount"].sum()
        des = df_m[df_m["kind"]=="Despesa"]["amount"].sum()
        lucro = rec - des
        st.info(f"Receita: {money(rec)} | Despesa: {money(des)} | Lucro: {money(lucro)}")
        # Botão PDF
        def pdf_relatorio_mensal():
            pdf = PDF(); draw_title(pdf, f"RELATORIO MENSAL - {mes:02d}/{ano}")
            pdf.set_font("Helvetica","",11)
            mc(pdf, f"Receita total: {money(rec)}")
            mc(pdf, f"Despesa total: {money(des)}")
            mc(pdf, f"Lucro: {money(lucro)}")
            pdf.ln(3); pdf.set_font("Helvetica","B",11); pdf.cell(0,8,"Lancamentos do mes:", ln=1, align="L")
            pdf.set_font("Helvetica","",10)
            pdf.set_fill_color(230,230,230)
            pdf.cell(25,8,"Data", border=1, align="C", fill=True)
            pdf.cell(25,8,"Tipo", border=1, align="C", fill=True)
            pdf.cell(40,8,"Categoria", border=1, align="L", fill=True)
            pdf.cell(80,8,"Descricao", border=1, align="L", fill=True)
            pdf.cell(25,8,"Valor", border=1, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
            for _,r in df_m.sort_values("dt").iterrows():
                pdf.cell(25,8,pd.to_datetime(r["dt"]).strftime("%d/%m/%Y"), border=1, align="C")
                pdf.cell(25,8,str(r["kind"]), border=1, align="C")
                pdf.cell(40,8,str(r.get("category",""))[:18], border=1, align="L")
                pdf.cell(80,8,str(r.get("description",""))[:40], border=1, align="L")
                pdf.cell(25,8,("{:.2f}".format(float(r.get("amount",0.0)))).replace(".",","), border=1, align="R", new_x="LMARGIN", new_y="NEXT")
            return _pdf_bytes(pdf)
        if st.button("📥 Baixar Relatorio Mensal (PDF)"):
            st.download_button("Download PDF", data=pdf_relatorio_mensal(), file_name=f"relatorio_{ano}_{mes:02d}.pdf", mime="application/pdf")
    else:
        st.info("Sem lançamentos cadastrados ainda.")

elif page=="Documentos / PDFs":
    st.subheader("Gerar Documentos")
    lst = get_json("/orders")
    df = pd.DataFrame(lst) if lst else pd.DataFrame()
    if df.empty:
        st.info("Cadastre uma OS primeiro.")
    else:
        sel_os = st.selectbox("Selecione a OS", df["id"].tolist(), format_func=lambda i: "OS #"+str(i)+" - "+(df.set_index("id").loc[i,"client_name"] or ""))
        od = get_json(f"/orders/{sel_os}")
        col1,col2 = st.columns(2)
        with col1:
            if st.button("📄 Baixar OS detalhada (PDF)"):
                pdf_bytes = pdf_os(od)
                st.download_button("Download OS detalhada", data=pdf_bytes, file_name=f"os_{sel_os}.pdf", mime="application/pdf")
        with col2:
            garantia = st.checkbox("Incluir garantia de 30 dias no recibo?", value=True)
            if st.button("🧾 Gerar Recibo (PDF)"):
                pdf_bytes = pdf_recibo(od, include_warranty=garantia)
                st.download_button("Download Recibo", data=pdf_bytes, file_name=f"recibo_{sel_os}.pdf", mime="application/pdf")

elif page=="Configurações":
    st.subheader("Dados da Oficina")
    s=get_json("/settings")
    with st.form("settings"):
        c1,c2=st.columns(2)
        with c1:
            company_name=st.text_input("Nome da oficina", s.get("company_name") or "")
            cnpj=st.text_input("CNPJ/CPF", s.get("cnpj") or "")
            phone=st.text_input("Telefone/WhatsApp", s.get("phone") or "")
        with c2:
            email=st.text_input("E-mail", s.get("email") or "")
            address=st.text_input("Endereço", s.get("address") or "")
            city=st.text_input("Cidade", s.get("city") or "")
            state=st.text_input("Estado (UF)", s.get("state") or "")
        if st.form_submit_button("Salvar"):
            put_json("/settings", dict(company_name=company_name, cnpj=cnpj, phone=phone, email=email, address=address, city=city, state=state))
            st.success("Atualizado!")
