import pandas as pd
import streamlit as st
from copy import deepcopy
import requests
from datetime import date, datetime
import plotly.express as px

#Em desenvolvimento
mypallete = list(px.colors.qualitative.Antique) + list(px.colors.qualitative.T10)
st.set_page_config(layout ="wide", initial_sidebar_state="auto", page_title='Receitas Municipais', page_icon=':material/monitoring:')
### desativado. Ativar em caso de falta de atualização do portal
#if datetime.now().month == 1:
#  date_fim = date(date.today().year-1, 12,31)
#else:
#  date_fim = date.today()
#date_inicio = date(date_fim.year-7, 1,1)

###Valores para o seletor de datas
#seletor_min_value_date = f"{date_inicio.year+1}-01-01"  #mais um porque vai comparar o ano da database com o ano anterior.
#if datetime.now().month == 1:
#  max_value_date = f"{date_fim.year}-12-31"
#else:
#  max_value_date = 'today'

date_fim = date.today()
date_inicio = date(date_fim.year-7, 1,1)

#datas que serão utilizados no seletor de datas
seletor_min_value_date = f"{date_inicio.year+1}-01-01"  #mais um porque vai comparar o ano da database com o ano anterior.
seletor_max_value_date = 'today'


#códigos das unidades gestoras. Usadas no seletor de unidades e como filtro para selecionar os valores que serão trabalhados e também para download dos dados
todos_cod_UG = {'Município de Itajaí': 1, 'Fundo Municipal de Saúde de Itajaí - FMS':26, 'Fundo Municipal de Turismo de Itajai - FUMTUR':27,'Instituto de Previdência de Itajaí - IPI':28,
                'Serviço Municipal de Água Saneamento Básico e Infraestrutura - SEMASA':29, 'Superintendência do Porto de Itajaí - PORTO':30, 'Fundação Cultural de Itajaí - FCI':33,
                'Fundação Genésio Miranda Lins - FGML':44, 'Fundação Municipal de Esporte e Lazer de Itajaí - FMEL':55, 'Instituto Itajaí Sustentável - INIS':66,
                'Fundo Municipal de Assistência Social do Município de Itajaí - FMAS':88, 'Fundo Municipal de Atendimento a Criança e Adolescente - FMACA':99}


@st.cache_data(ttl ="1d")
def load_data():
  #data = pd.read_feather('teste_receitas.feather')
  #cod_UG = 1
  try:

    data=pd.DataFrame()
    tipos_movimentos = ['Apropriação de retenção/consignação', 'Arrecadação de receita', 'Estorno de apropriação de retenção/consignação',
                        'Estorno de arrecadação de receita', 'Estorno de reconhecimento de receita', 'Estorno de restituição de receita',
                        'Previsão de Receita','Reconhecimento de receita', 'Restituição de receita', ]

    for year in range(date_inicio.year, date_fim.year+1):
      for cod_UG in list(todos_cod_UG.values()):
        link = f'https://portaltransparencia.itajai.sc.gov.br/epublica-portal/rest/itajai/api/v1/receita?periodo_inicial=01/{year}&periodo_final=12/{year}&codigo_unidade={cod_UG}'
        r = requests.get(link, verify = False)
        data_json = r.json()
        temp = pd.json_normalize(data_json['registros'], meta=[['registro', 'naturezaReceita', 'subdetalhamento3' ,'codigo'], ['registro', 'receita', 'tipoReceita'],['registro','unidadeGestora', 'codigo'],['registro','unidadeGestora', 'denominacao'],
                                  ['registro', 'naturezaReceita', 'categoriaEconomica', 'denominacao'], ['registro','naturezaReceita', 'origem', 'denominacao'], ['registro','naturezaReceita', 'especie', 'denominacao'],
                                  ['registro','naturezaReceita', 'rubrica', 'denominacao'],  ['registro', 'naturezaReceita', 'alinea', 'denominacao'],['registro', 'naturezaReceita', 'subalinea','denominacao'],
                                  ['registro', 'naturezaReceita', 'subdetalhamento1','denominacao'], ['registro', 'naturezaReceita', 'subdetalhamento2','denominacao'], ['registro','naturezaReceita', 'subdetalhamento3','denominacao'], ['registro', 'listFonteRecursos']],
                                  record_path=['registro','listMovimentos'])
        temp['Ano'], temp['Mês'], temp['Dia'] = temp['dataMovimento'].str.split("-", expand=True)[0], temp['dataMovimento'].str.split("-", expand=True)[1], temp['dataMovimento'].str.split("-", expand=True)[2]
        temp['Competência'] =  temp['Ano'] + "-"+ temp['Mês']
        temp['cod_UG'] = cod_UG

        temp_pivot = pd.pivot_table(temp,index = ['Ano', 'Mês', 'Dia', 'Competência', 'cod_UG', 'registro.naturezaReceita.subdetalhamento3.codigo', 'registro.naturezaReceita.categoriaEconomica.denominacao',
            'registro.naturezaReceita.origem.denominacao', 'registro.naturezaReceita.especie.denominacao',
            'registro.naturezaReceita.rubrica.denominacao', 'registro.naturezaReceita.alinea.denominacao',
            'registro.naturezaReceita.subalinea.denominacao','registro.naturezaReceita.subdetalhamento1.denominacao',
            'registro.naturezaReceita.subdetalhamento2.denominacao','registro.naturezaReceita.subdetalhamento3.denominacao',],
                                    columns= 'tipoMovimento', values='valorMovimento', aggfunc='sum',fill_value=0 )
        temp_pivot.reset_index(inplace=True)

        for tipo in tipos_movimentos:
          if tipo not in temp_pivot.columns:
            temp_pivot.insert(len(temp_pivot.columns),tipo, 0)

        temp_pivot['Lançado'] = temp_pivot['Reconhecimento de receita'] - temp_pivot['Estorno de reconhecimento de receita']
        temp_pivot['Arrecadação Líquida'] = (temp_pivot['Arrecadação de receita'] +temp_pivot['Apropriação de retenção/consignação']+temp_pivot['Restituição de receita']-
                            temp_pivot['Estorno de apropriação de retenção/consignação']-temp_pivot['Estorno de arrecadação de receita']-
                            temp_pivot['Estorno de restituição de receita'])

        data = pd.concat([data, temp_pivot])

    dict_subalinea_receitas = {"Imposto sobre a Propriedade Predial e Territorial Urbana":"IPTU",
    "Imposto sobre Transmissão “Inter Vivos” de Bens Imóveis e de Direitos Reais sobre Imóveis":"ITBI",
    "Impostos sobre Transmissão “Inter Vivos” de Bens Imóveis e de Direitos Reais sobre Imóveis":"ITBI",
    'Impostos sobre Transmissão "Inter Vivos" de Bens Imóveis e de Direitos Reais sobre Imóveis':"ITBI",
    "Imposto sobre a Renda":"I. Renda",
    "Imposto sobre Serviços de Qualquer Natureza":"ISS",
    "Taxa":"Taxas",
    "Taxass":"Taxas",
    "ISS - ISSQN":"ISS",
    "Contribuição para o Custeio do Serviço de Iluminação Pública":"COSIP",
    "Cota-Parte do ICMS":"ICMS",
    "Cota-Parte do IPI - Municípios":"IPI",
    "Cota-Parte do IPVA": "IPVA",
    "Cota-Parte do Fundo de Participação do Municípios":"FPM",
    "Cota-Parte do Fundo de Participação dos Municípios":"FPM",
    "FUNDEB":"FUNDEB¹"}


    for key in dict_subalinea_receitas:
      mask = data['registro.naturezaReceita.subalinea.denominacao'].str.contains(key, case=False)
      data.loc[mask,'Classificação'] = dict_subalinea_receitas[key]
      data['registro.naturezaReceita.subdetalhamento1.denominacao'] = data['registro.naturezaReceita.subdetalhamento1.denominacao'].str.replace(key,dict_subalinea_receitas[key], case=False)
      data['registro.naturezaReceita.subdetalhamento2.denominacao'] = data['registro.naturezaReceita.subdetalhamento2.denominacao'].str.replace(key,dict_subalinea_receitas[key], case=False)



    #mask_a1 = data['registro.naturezaReceita.origem.denominacao'].str.contains("Transferências Correntes", regex=True)
    mask_a1 = data['registro.naturezaReceita.subdetalhamento3.codigo'].str.startswith('17')
    data.loc[mask_a1,'Classificação'] = data.loc[mask_a1,'Classificação'].fillna('Outras Transferências')

    mask = data['registro.naturezaReceita.subdetalhamento3.codigo'].str.startswith('7')
    data.loc[mask,'Classificação'] = 'Receitas Correntes Intraorçamentárias'

    mask = data['registro.naturezaReceita.subdetalhamento3.codigo'].str.startswith('8')
    data.loc[mask,'Classificação'] = 'Receitas de Capital Intraorçamentárias'

    mask = data['registro.naturezaReceita.subdetalhamento3.codigo'].str.startswith('2')
    data.loc[mask,'Classificação'] = 'Receitas de Capital'

    data['Classificação'] = data['Classificação'].fillna('Outras Receitas')

    data['data_registro'] = pd.to_datetime(pd.DataFrame({'year': data['Ano'],'month': data['Mês'],'day': data['Dia']}))

    data_atualizacao = date.today()

  except:
    data = pd.read_feather('data_original_bkp_3_12_26.feather')
    data_atualizacao = date(2026,12,3)


  return data, data_atualizacao

data_original, data_atualizacao = load_data()

col0A,  col0B = st.columns([0.85,0.15])
with col0A:
   st.header('Painel de Receitas - Município de Itajaí')
   #st.image(image='banner3 - Copia.png')
with col0B:
  st.caption('')
  st.caption('')
  st.caption(f'Última Atualização em {data_atualizacao}')

with st.container(border=True):
  col1A,col1B, col1D = st.columns([0.25,0.25, 0.5])
  with col1D:

    date_base = st.date_input('Selecione a data de referência', value=seletor_max_value_date, min_value=seletor_min_value_date, max_value = seletor_max_value_date,
                              on_change=None, format="DD/MM/YYYY", disabled=False, label_visibility="visible",)
    unidades_selecionadas = st.multiselect(label = "Selecione a(s) unidade(s):", options = list(todos_cod_UG.keys()), default= list(todos_cod_UG.keys())[0]) #########

    #######################corrigir #transformar unidades selecionadas em values
    #data = deepcopy(data_original[data_original['registro.unidadeGestora.codigo'].isin(unidades_selecionadas)])
    data = deepcopy(data_original[data_original['cod_UG'].isin(list(map(todos_cod_UG.get, unidades_selecionadas)))])

    if len(data) == 0:
      st.header('Período ou Unidades Gestoras inválidos. Por favor selecione dados válidos.')
    else:
      data_until = pd.DataFrame()
      for year in range(date_inicio.year, date_fim.year+1):
        temp_until = data[(data['Ano'] == str(year)) & (data['data_registro'] <=datetime(year, date_base.month, date_base.day))]
        data_until = pd.concat([data_until, temp_until])

      data_until_arrecadado = pd.pivot_table(data_until, index=['Ano', 'Classificação'], aggfunc='sum', values='Arrecadação Líquida')
      data_until_arrecadado.rename(columns={'Arrecadação Líquida':'Arrecadação Líquida Parcial'}, inplace = True)
      receita_prevista = pd.pivot_table(data, index=['Ano', 'Classificação'], aggfunc='sum', values='Previsão de Receita')
      data_total_arrecadado = pd.pivot_table(data, index=['Ano', 'Classificação'], aggfunc='sum', values='Arrecadação Líquida')
      data_total_arrecadado.rename(columns={'Arrecadação Líquida':'Arrecadação Líquida Total'}, inplace=True)
      data_joined = pd.concat([receita_prevista, data_until_arrecadado, data_total_arrecadado], axis=1)
      data_joined.reset_index(inplace = True)
      data_joined['% Arrecadado da Previsão'] = data_joined['Arrecadação Líquida Parcial']/data_joined['Previsão de Receita']
      data_joined['% Arrecadado do total anual'] = data_joined['Arrecadação Líquida Parcial']/data_joined['Arrecadação Líquida Total']
      data_joined['% Arrecadado Total da Previsão'] = data_joined['Arrecadação Líquida Total']/data_joined['Previsão de Receita']
      data_joined_somado = pd.pivot_table(data_joined, index='Ano', aggfunc='sum', values = ['Arrecadação Líquida Parcial','Previsão de Receita', 'Arrecadação Líquida Total'])
      data_joined_somado['% Arrecadado da Previsão'] = data_joined_somado['Arrecadação Líquida Parcial']/data_joined_somado['Previsão de Receita']
      data_joined_somado.reset_index(inplace = True)
      year_today = date_base.year
      year_last = year_today - 1
      metric_A = (data_joined[data_joined['Ano'] == str(year_today)])['Previsão de Receita'].sum()/1000000
      metric_B = (data_joined[data_joined['Ano'] == str(year_today)])['Arrecadação Líquida Parcial'].sum()/1000000
      metric_A_0 = (data_joined[data_joined['Ano'] == str(year_last)])['Previsão de Receita'].sum()/1000000
      metric_B_0 = (data_joined[data_joined['Ano'] == str(year_last)])['Arrecadação Líquida Parcial'].sum()/1000000
      delta_A = (metric_A-metric_A_0)/metric_A_0
      delta_B = (metric_B-metric_B_0)/metric_B_0

  if len(data) != 0:
    with col1A:
      st.metric(label = f"Receita Prevista - {year_today}", value = f"R$ {metric_A:.1f} milhões", delta = f"{delta_A:.2%} em relação à {year_last}")

    with col1B:
      st.metric(label = f'Total Arrecadado até {date_base.strftime("%d/%m/%y")}', value = f"R$ {metric_B:.1f} milhões", delta = f'{delta_B:.2%} em relação à {date_base.strftime("%d/%m")}/{year_last}' )

with st.container(border=True):
  col2b, col2a = st.columns([0.5,0.5])
  with col2b:
    fig2B = px.bar(data_joined_somado, y="Ano", x='Arrecadação Líquida Parcial',title = f'Arrecadação Líquida até o dia {date_base.strftime("%d/%m")} de cada ano' ,
                     template = 'plotly_white', color = 'Ano',color_discrete_sequence=mypallete, orientation = 'h',  text_auto='.2s')
    fig2B.update_traces(width=1, texttemplate='R$ %{x:.3s}')
    fig2B.update_layout(xaxis_title=None, yaxis_title=None, )
    fig2B.update_layout(uniformtext_minsize=12, margin=dict(t=35, l=10, r=10, b=0))
    fig2B.update_layout(title=dict(y=0.98,x=0.5, xanchor='center',yanchor='top'))
   
    st.plotly_chart(fig2B,use_container_width=True)
  with col2a:    
    fig2A = px.sunburst(data_until[data_until['Ano']==str(date_base.year)], values='Arrecadação Líquida', 
                        path=['Ano','registro.naturezaReceita.origem.denominacao', 'registro.naturezaReceita.alinea.denominacao'] , color_discrete_sequence=mypallete, 
                        template ="plotly_white", title =f'Origem das receitas arrecadadas até {date_base.strftime("%d/%m/%y")}',
                        maxdepth = 2)
    fig2A.update_layout(uniformtext_minsize=12, margin=dict(t=35, l=0, r=0, b=0))
    fig2A.update_layout(title=dict(y=0.98,x=0.5, xanchor='center',yanchor='top'))
    fig2A.update_traces(textinfo="label+percent parent")
    st.plotly_chart(fig2A, use_container_width =True, key="chart_fig_2A")

data_until[data_until['Ano']==str(date_base.year)]


    

arrecadacao_mensal_parcial_A = pd.pivot_table(data = data_until[data_until['Ano']==str(date_base.year)], index= ['Classificação', 'registro.naturezaReceita.origem.denominacao'], columns='Competência', values = 'Arrecadação Líquida', fill_value=0, aggfunc='sum')/1000000
arrecadacao_mensal_parcial_A["Total Atual"] = arrecadacao_mensal_parcial_A.sum(axis=1,numeric_only=True)
arrecadacao_mensal_parcial_0 = pd.pivot_table(data = data_until[data_until['Ano']==str(date_base.year-1)], index= ['Classificação', 'registro.naturezaReceita.origem.denominacao'], columns='Competência', values = 'Arrecadação Líquida', fill_value=0, aggfunc='sum')/1000000
arrecadacao_mensal_parcial_0["Ano Anterior"] = arrecadacao_mensal_parcial_0.sum(axis=1,numeric_only=True)
arrecadacao_mensal_parcial_A = arrecadacao_mensal_parcial_A.join(arrecadacao_mensal_parcial_0["Ano Anterior"], how='outer')
arrecadacao_mensal_parcial_A['Variação R$'] = arrecadacao_mensal_parcial_A['Total Atual'] - arrecadacao_mensal_parcial_A['Ano Anterior']
arrecadacao_mensal_parcial_A.sort_values(by='Total Atual', inplace= True,ascending=False)
arrecadacao_mensal_parcial_A.reset_index('registro.naturezaReceita.origem.denominacao'	,inplace=True)
arrecadacao_mensal_parcial_A.rename(columns={'registro.naturezaReceita.origem.denominacao':'Natureza da Receita - Origem', 'Classificação':'Receita'}, inplace=True)
arrecadacao_mensal_parcial_A.loc['Total'] = arrecadacao_mensal_parcial_A.sum(numeric_only=True)
arrecadacao_mensal_parcial_A['Variação %'] = (arrecadacao_mensal_parcial_A['Total Atual'] - arrecadacao_mensal_parcial_A['Ano Anterior'])/arrecadacao_mensal_parcial_A['Ano Anterior']
arrecadacao_mensal_parcial_A.fillna(0, inplace = True)
arrecadacao_mensal_parcial_A.rename_axis('Receita', inplace=True)
arrecadacao_mensal_parcial_A.at['Total', 'Natureza da Receita - Origem'] = ''
subset = list(arrecadacao_mensal_parcial_A.columns)[1:-1]
arrecadacao_mensal_parcial_A_format = arrecadacao_mensal_parcial_A.style.format(subset = subset, formatter='{:.2f}M', decimal=',')
arrecadacao_mensal_parcial_A_format.format(subset = 'Variação %', formatter ='{:.1%}')
#arrecadacao_mensal_parcial_A_format.set_caption(f'Arrecadação Líquida até {date_base.strftime("%d/%m")} de cada ano')
#arrecadacao_mensal_parcial_A_format

with st.expander(label = f'Detalhar mensalmente as receitas do ano {date_base.year}', expanded=False, icon=None, ):
  arrecadacao_mensal_parcial_A_format

with st.container(border=True):
  if 'Município de Itajaí' in unidades_selecionadas:
    default_colunas = ['ISS', 'ICMS']
  else:
    default_colunas = data_joined['Classificação'].unique()[0]

  colunas = st.pills(label = '', options = data_joined['Classificação'].unique(), selection_mode = 'multi', default = default_colunas)


  col3A, col3B = st.columns([0.5,0.5])
  with col3A:
    fig3B = px.bar(data_joined[data_joined['Classificação'].isin(colunas)], x="Ano", y='Arrecadação Líquida Parcial', title = f'Arrecadação Líquida por rúbrica até o dia {date_base.strftime("%d/%m")} de cada ano',
              color='Classificação', barmode='group',text_auto='.3s', color_discrete_sequence=mypallete, template ="plotly_white")
    fig3B.update_layout(uniformtext_minsize=10, uniformtext_mode='hide')
    fig3B.update_layout(legend=dict(x = 0.5, y=-0.25,xanchor="center",yanchor="bottom", orientation='h'), xaxis_title=None, yaxis_title=None, title={'x': 0.5,'xanchor': 'center'},)
    fig3B.update_layout(uniformtext_minsize=12, margin=dict(t=35, l=0, r=0, b=0))
    fig3B.update_layout(title=dict(y=0.98,x=0.5, xanchor='center',yanchor='top'))
    st.plotly_chart(fig3B, use_container_width=True,  config = {'staticPlot': True} )
  with col3B:

    fig3A = px.bar(data_joined[data_joined['Classificação'].isin(colunas)], x="Ano", y='% Arrecadado da Previsão', title = f'Arrecadação Líquida em função da Receita Prevista até o dia {date_base.strftime("%d/%m")} de cada ano',
                  color='Classificação', barmode='group',text_auto='.2%', color_discrete_sequence=mypallete, template ="plotly_white")    
    fig3A.update_layout(uniformtext_minsize=10, uniformtext_mode='hide')
    fig3A.update_layout(legend=dict(x = 0.5, y=-0.25,xanchor="center",yanchor="bottom", orientation='h'), xaxis_title=None, yaxis_title=None, title={'x': 0.5,'xanchor': 'center'},)
    fig3A.update_layout(uniformtext_minsize=12, margin=dict(t=35, l=0, r=0, b=0))
    fig3A.update_layout(title=dict(y=0.98,x=0.5, xanchor='center',yanchor='top'))
    st.plotly_chart(fig3A, use_container_width=True,  config = {'staticPlot': True} )

with st.container(border=True):
  #st.badge('Estrutura das Receitas', width  = 'stretch')
  fig4 = px.treemap(data_frame=data_until[data_until['Ano']==str(date_base.year)], values='Arrecadação Líquida',
                    path=['Ano', 'Classificação','registro.naturezaReceita.subdetalhamento1.denominacao','registro.naturezaReceita.subdetalhamento2.denominacao',],
                    maxdepth=2, color='Classificação', color_discrete_map={'(?)':'white'},
                    color_discrete_sequence=mypallete)
  fig4.update_traces(textinfo='label+percent root+value')
  fig4.update_traces(hovertemplate='%{label}<br>Valor=R$ %{value}<extra></extra>',textfont=dict(size=20), marker=dict(cornerradius=8), marker_line_color="black")
  fig4.update_layout(margin=dict(t=0, b=0))
  st.plotly_chart(fig4, use_container_width=True)

with st.container(border=True):
  data_until_impostos = deepcopy(data_until[(data_until['registro.naturezaReceita.especie.denominacao']=="Impostos") & (data_until['Classificação']!="I. Renda")])
  data_until_impostos['Classificação_2'] = data_until_impostos['Classificação']
  mask = data_until_impostos['registro.naturezaReceita.subdetalhamento3.denominacao'].str.contains('Ativa')
  data_until_impostos.loc[mask,'Classificação_2'] = 'Dívida Ativa'
  data_until_impostos_pivot = pd.pivot_table(data_until_impostos,index = ['Ano', 'Classificação_2'], aggfunc='sum', values = 'Arrecadação Líquida')
  data_until_impostos_pivot.reset_index(inplace=True)
  if len(data_until_impostos_pivot)>0:
    fig5 = px.bar(data_until_impostos_pivot, x="Ano", y='Arrecadação Líquida', color = 'Classificação_2', template = 'plotly_white', color_discrete_sequence=mypallete,  text_auto='.3s', title = f'Impostos arrecadados até o dia {date_base.strftime("%d/%m")} de cada ano' )
    fig5.update_traces(marker=dict(cornerradius=8), marker_line_color="black")
    fig5.update_layout(legend=dict(x = 0.5, y=-0.25,xanchor="center",yanchor="bottom", orientation='h'), xaxis_title=None, yaxis_title=None, title={'x': 0.5,'xanchor': 'center'}, legend_title_text='')
    st.plotly_chart(fig5, use_container_width=True)
  else:
    st.subheader('Arrecadação de impostos não aplicável à(s) unidade(s) gestora(s). Por favor selecione a unidade "Município de Itajaí"')
