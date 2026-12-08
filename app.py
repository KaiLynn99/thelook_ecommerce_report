# https://cafe.naver.com/jjdev/19687

import streamlit as st
from datetime import date
import json
from google.cloud import bigquery
from google.oauth2 import service_account


# 전체 페이지 설정
st.set_page_config(layout='wide')



## 1. BigQuery 인증 및 연결

# secrets.toml에 저장된 JSON 인증 정보 불러오기
key_json = st.secrets['gcp_service_account_json']

# JSON 문자열을 딕셔너리로 변환
key = json.loads(key_json)

# 서비스 계정 인증 객체 생성
credentials = service_account.Credentials.from_service_account_info(key)

# BigQuery Client 생성
client = bigquery.Client(
    project=key['project_id'],
    credentials=credentials
)



## 2. BigQuery 쿼리 실행 함수

# 모든 쿼리에 공통으로 적용
# 최대 청구 데이터 처리량 : 1GiB
# BigQuery Storage API 사용 비활성화

def run_query(query):
    return client.query(
        query,
        job_config=bigquery.QueryJobConfig(
            maximum_bytes_billed=1024 ** 3
        )
    ).to_dataframe(create_bqstorage_client=False)



## 3. 보고서 제목

st.title('theLook eCommerce 분석 보고서')
st.caption('BigQuery 샘플 데이터를 활용한 분석 포트폴리오 예시')

st.markdown(
    '[BigQuery 연결 설명](https://cafe.naver.com/jjdev/19686)'
)

st.markdown(
    '[수업 소스](https://cafe.naver.com/jjdev/19687)'
)

st.divider()



## 4. 사이드바 구성

st.sidebar.header('보고서 메뉴')

### 분석 페이지 선택

page = st.sidebar.selectbox(
    '분석 페이지 선택',
    [
        '종합 요약',
        '매출 분석',
        '상품 분석',
        '고객 분석',
        '구매 분석',
        '주문/배송 분석'
    ]
)



### 분석 기간 설정

today = date.today()

# 시작일 기본값 : 올해 1월 1일
start_date = st.sidebar.date_input(
    '시작일',
    value=date(today.year, 1, 1)
)

# 종료일 기본값 : 오늘 날짜
end_date = st.sidebar.date_input(
    '종료일',
    value=today
)



### 날짜 유효성 검증

# 시작일이 종료일보다 늦으면 실행 중단
if start_date > end_date:
    st.error('시작일은 종료일보다 늦을 수 없습니다.')
    st.stop()

st.caption(f'분석 기간 : {start_date} ~ {end_date}')



## 5. 종합 요약

if page == '종합 요약':

    st.header('종합 요약')
    st.caption('종합 KPI')


    ### 종합 KPI 조회

    query1 = f'''
        SELECT
            COALESCE(SUM(IF(status = 'Complete', sale_price, 0)), 0)
                AS revenue,
            COUNT(DISTINCT IF(status = 'Complete', order_id, NULL))
                AS orders,
            COUNT(DISTINCT IF(status = 'Complete', user_id, NULL))
                AS customers,
            COUNTIF(status = 'Returned') AS returned_items,
            COUNT(*) AS all_items
        FROM `bigquery-public-data.thelook_ecommerce.order_items`
        WHERE DATE(created_at) BETWEEN '{start_date}' AND '{end_date}'
    '''

    summary = run_query(query1)


    ### KPI 데이터 추출

    summary_revenue = summary.loc[0, 'revenue']
    summary_orders = summary.loc[0, 'orders']
    summary_customers = summary.loc[0, 'customers']
    summary_all_items = summary.loc[0, 'all_items']
    summary_returned_items = summary.loc[0, 'returned_items']


    ### 핵심 지표 표시

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        '완료된 매출총액',
        f'${summary_revenue:,.2f}'
    )

    c2.metric(
        '완료된 주문 수',
        f'{summary_orders:,}건'
    )

    c3.metric(
        '완료된 주문 고객 수',
        f'{summary_customers:,}명'
    )

    c4.metric(
        '전체 주문 상품 수',
        f'{summary_all_items:,}개'
    )


    ### 반품률 계산

    # 전체 주문 상품 중 반품된 상품의 비율
    # 0으로 나누는 오류 방지

    if summary_all_items > 0:
        return_r = summary_returned_items / summary_all_items
    else:
        return_r = 0

    st.caption(f'반품된 상품 비율 : {return_r:.2%}')

    st.divider()


    ### 월별 완료 주문 수

    st.subheader('월별 완료 주문 수')

    query1_2 = f'''
        SELECT
            DATE_TRUNC(DATE(created_at), MONTH) AS month,
            COUNT(DISTINCT IF(status = 'Complete', order_id, NULL))
                AS orders
        FROM `bigquery-public-data.thelook_ecommerce.order_items`
        WHERE DATE(created_at) BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY month
        ORDER BY month
    '''

    summary_chart = run_query(query1_2)

    if summary_chart.empty:
        st.info('선택한 기간의 데이터가 없습니다.')
    else:
        st.line_chart(
            summary_chart,
            x='month',
            y='orders'
        )



## 6. 매출 분석

elif page == '매출 분석':

    st.header('매출 분석')
    st.write('월별, 국가별 매출 분석')


    ### 월별 매출 분석

    query2_1 = f'''
        SELECT
            DATE_TRUNC(DATE(created_at), MONTH) AS month,
            SUM(sale_price) AS revenue,
            COUNT(DISTINCT order_id) AS orders
        FROM `bigquery-public-data.thelook_ecommerce.order_items`
        WHERE status = 'Complete'
            AND DATE(created_at)
                BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY month
        ORDER BY month
    '''

    df2_1 = run_query(query2_1)

    if df2_1.empty:
        st.info('선택한 기간의 데이터가 없습니다.')

    else:
        st.subheader('월별 매출 테이블')

        st.dataframe(
            df2_1,
            hide_index=True
        )

        st.subheader('월별 매출 분석 차트')

        st.line_chart(
            df2_1,
            x='month',
            y='revenue'
        )

        st.subheader('월별 완료 주문 수')

        st.bar_chart(
            df2_1,
            x='month',
            y='orders'
        )

    st.divider()



    ### 국가별 매출 분석

    # users와 order_items 테이블 결합
    # 매출 상위 10개 국가 조회

    query2_2 = f'''
        SELECT
            u.country AS country,
            SUM(oi.sale_price) AS revenue,
            COUNT(DISTINCT oi.order_id) AS orders
        FROM `bigquery-public-data.thelook_ecommerce.order_items` oi
        JOIN `bigquery-public-data.thelook_ecommerce.users` u
            ON oi.user_id = u.id
        WHERE oi.status = 'Complete'
            AND DATE(oi.created_at)
                BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY u.country
        ORDER BY revenue DESC
        LIMIT 10
    '''

    df2_2 = run_query(query2_2)

    if df2_2.empty:
        st.info('선택한 기간의 데이터가 없습니다.')

    else:
        st.subheader('국가별 매출 테이블')

        st.dataframe(
            df2_2,
            hide_index=True
        )

        st.subheader('국가별 매출 분석 차트')

        st.bar_chart(
            df2_2,
            x='country',
            y='revenue',
            color='#FF0000'
        )

        st.subheader('국가별 완료 주문 수')

        st.bar_chart(
            df2_2,
            x='country',
            y='orders',
            color='#00AA00'
        )



## 7. 상품 분석

elif page == '상품 분석':

    st.header('상품 분석')
    st.caption('카테고리 및 브랜드별 매출 분석')


    ### 카테고리별 매출 분석

    query3_1 = f'''
        SELECT
            p.category,
            ROUND(SUM(oi.sale_price), 2) AS revenue,
            COUNT(*) AS item_count
        FROM `bigquery-public-data.thelook_ecommerce.order_items` oi
        JOIN `bigquery-public-data.thelook_ecommerce.products` p
            ON oi.product_id = p.id
        WHERE oi.status = 'Complete'
            AND DATE(oi.created_at)
                BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY p.category
        ORDER BY revenue DESC
        LIMIT 10
    '''

    df3_1 = run_query(query3_1)

    if df3_1.empty:
        st.info('선택한 기간의 데이터가 없습니다.')

    else:
        st.subheader('카테고리별 매출 테이블')

        st.dataframe(
            df3_1,
            hide_index=True
        )

        st.subheader('매출 상위 10개 카테고리')

        st.bar_chart(
            df3_1,
            x='category',
            y='revenue'
        )

    st.divider()



    ### 브랜드별 매출 분석

    query3_2 = f'''
        SELECT
            p.brand,
            ROUND(SUM(oi.sale_price), 2) AS revenue,
            COUNT(*) AS item_count
        FROM `bigquery-public-data.thelook_ecommerce.order_items` oi
        JOIN `bigquery-public-data.thelook_ecommerce.products` p
            ON oi.product_id = p.id
        WHERE oi.status = 'Complete'
            AND DATE(oi.created_at)
                BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY p.brand
        ORDER BY revenue DESC
        LIMIT 10
    '''

    df3_2 = run_query(query3_2)

    if df3_2.empty:
        st.info('선택한 기간의 데이터가 없습니다.')

    else:
        st.subheader('브랜드별 매출 테이블')

        st.dataframe(
            df3_2,
            hide_index=True
        )

        st.subheader('매출 상위 10개 브랜드')

        st.bar_chart(
            df3_2,
            x='brand',
            y='revenue'
        )



## 8. 고객 분석

elif page == '고객 분석':

    st.header('고객 분석')
    st.info('추후 수업에서 작성 예정입니다.')



## 9. 구매 분석

elif page == '구매 분석':

    st.header('구매 분석')
    st.info('추후 수업에서 작성 예정입니다.')



## 10. 주문 및 배송 분석

elif page == '주문/배송 분석':

    st.header('주문/배송 분석')
    st.info('추후 수업에서 작성 예정입니다.')



## 11. 예외 처리

else:
    st.error('잘못된 선택입니다.') 