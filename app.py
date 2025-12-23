import streamlit as st
import pandas as pd
import os

# 1. 페이지 초기 설정
st.set_page_config(
    page_title="식품 영양성분 랭킹 시스템",
    page_icon="🥦",
    layout="wide"
)

# 2. 데이터 로드 및 전처리 함수
@st.cache_data
def load_and_process_data(file_path):
    """
    CSV 파일을 읽고 데이터프레임을 정제합니다.
    Streamlit Cloud 환경에서도 동작하도록 인코딩 예외 처리를 포함합니다.
    """
    if not os.path.exists(file_path):
        return None, "파일을 찾을 수 없습니다."

    # 인코딩 후보군 (UTF-8-SIG는 BOM이 있는 한글 파일에 유용)
    encodings = ['utf-8-sig', 'cp949', 'euc-kr', 'utf-8']
    df_raw = None
    
    for enc in encodings:
        try:
            # 헤더 정보 확인 (행 1: 컬럼명, 행 2: 단위)
            # skiprows=[0]을 통해 첫 번째 행(메타정보) 제외
            df_raw = pd.read_csv(file_path, encoding=enc, skiprows=[0])
            break
        except Exception:
            continue
            
    if df_raw is None:
        return None, "파일 인코딩을 지원하지 않습니다."

    # 컬럼 이름 정리
    # Row 0은 한글 컬럼명, Row 1은 단위(g, mg 등)입니다.
    # 데이터는 Row 2부터 시작하므로 단위를 포함한 컬럼명을 만듭니다.
    cols = df_raw.columns.tolist()
    units = df_raw.iloc[0].tolist()
    
    new_cols = []
    for col, unit in zip(cols, units):
        col_name = str(col).strip().replace('\n', ' ')
        unit_name = str(unit).strip() if pd.notna(unit) else ""
        
        # 'Unnamed' 컬럼이나 중복 제거
        if "Unnamed" in col_name:
            new_cols.append(unit_name if unit_name else col_name)
        elif unit_name and unit_name not in ["nan", ""]:
            new_cols.append(f"{col_name} ({unit_name})")
        else:
            new_cols.append(col_name)

    # 실제 데이터만 추출 (단위 행 제외)
    df = df_raw.iloc[1:].copy()
    df.columns = new_cols
    
    # 3. 데이터 정제 (숫자형 변환)
    # 분석에 필요한 영양성분 컬럼들 (에너지 이후부터)
    # 기본 정보: 식품군, 식품명, 출처 등
    nutrient_start_idx = 5 
    nutrient_cols = df.columns[nutrient_start_idx:].tolist()
    
    # 숫자 데이터 전처리: '-'는 0으로, 천단위 구분기호 ',' 제거
    for col in nutrient_cols:
        df[col] = df[col].astype(str).str.replace(',', '').replace('-', '0').replace('nan', '0')
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
    return df, nutrient_cols

# 3. 메인 앱 실행 로직
def main():
    st.title("🥦 식품 영양성분 랭킹 분석기")
    st.info("국가표준식품성분 데이터를 기반으로 각 성분별 우수 식품을 확인하세요.")

    # 파일 경로 설정 (Streamlit Cloud 환경 호환)
    # app.py와 같은 폴더에 있는 food.csv를 찾습니다.
    base_path = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(base_path, "food.csv")

    # 데이터 불러오기
    df, nutrient_cols = load_and_process_data(file_path)

    if df is not None:
        # --- 사이드바 검색 및 필터 ---
        with st.sidebar:
            st.header("⚙️ 분석 설정")
            
            # 1. 영양성분 선택
            selected_nutrient = st.selectbox(
                "분석할 영양성분을 선택하세요",
                nutrient_cols,
                index=nutrient_cols.index("단백질 (g)") if "단백질 (g)" in nutrient_cols else 0
            )
            
            # 2. 순위 개수 설정
            top_n = st.slider("표시할 순위 범위", 5, 50, 10)
            
            # 3. 식품군 필터
            food_groups = ["전체"] + sorted(df["식품군"].unique().tolist())
            selected_group = st.selectbox("식품군 필터", food_groups)
            
            # 4. 키워드 검색
            search_query = st.text_input("식품명 내 검색 (예: 닭가슴살)", "")

        # --- 데이터 필터링 ---
        display_df = df.copy()
        
        if selected_group != "전체":
            display_df = display_df[display_df["식품군"] == selected_group]
            
        if search_query:
            display_df = display_df[display_df["식품명"].str.contains(search_query, na=False)]

        # --- 결과 표시 ---
        if not display_df.empty:
            # 선택한 성분 기준 내림차순 정렬
            ranked_df = display_df.sort_values(by=selected_nutrient, ascending=False).head(top_n)
            
            # 상단 요약 카드
            best_food = ranked_df.iloc[0]
            st.success(f"💡 선택하신 조건에서 **{selected_nutrient}** 함량이 가장 높은 식품은 **[{best_food['식품명']}]** 입니다.")

            # 레이아웃 구성
            col1, col2 = st.columns([1.2, 0.8])
            
            with col1:
                st.subheader(f"🏆 {selected_nutrient} 랭킹 TOP {top_n}")
                # 표시할 주요 컬럼 선택
                cols_to_show = ["식품군", "식품명", selected_nutrient, "에너지 (kcal)"]
                # 존재하는 컬럼만 필터링
                actual_show_cols = [c for c in cols_to_show if c in ranked_df.columns]
                
                st.dataframe(
                    ranked_df[actual_show_cols].reset_index(drop=True),
                    use_container_width=True
                )

            with col2:
                st.subheader("📊 시각화 차트")
                # 차트용 데이터 (이름이 너무 길면 잘리므로 간단히 표시)
                chart_data = ranked_df.copy()
                chart_data['식품명_단축'] = chart_data['식품명'].apply(lambda x: x[:15] + '..' if len(x) > 15 else x)
                st.bar_chart(data=chart_data, x="식품명_단축", y=selected_nutrient)
                
            # 전체 데이터 확장 보기
            with st.expander("🔍 선택된 상위 식품 상세 정보 보기"):
                st.write(ranked_df)
        else:
            st.warning("검색 조건에 해당되는 식품이 없습니다.")
            
    else:
        # 파일을 찾을 수 없는 경우 가이드 제공
        st.error(f"데이터 파일(`food.csv`)을 찾을 수 없습니다.")
        st.markdown(f"""
        ### 📂 해결 방법:
        1. GitHub 저장소에 `food.csv` 파일이 업로드되어 있는지 확인하세요.
        2. 파일명이 정확히 `food.csv`인지 확인하세요 (대소문자 구분).
        3. `app.py`와 같은 폴더(Root)에 위치해야 합니다.
        
        **현재 인식된 경로:** `{file_path}`
        """)

if __name__ == "__main__":
    main()