import streamlit as st
import os
from datetime import datetime, timedelta
from backend import QCMGenerator
import time
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Générateur de QCM IA",
    page_icon="📝",
    layout="wide"
)

if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False
if 'login_attempts' not in st.session_state:
    st.session_state.login_attempts = {}
if 'themes' not in st.session_state:
    st.session_state.themes = []
if 'contents' not in st.session_state:
    st.session_state.contents = []
if 'generated_questions' not in st.session_state:
    st.session_state.generated_questions = None
if 'generated_course' not in st.session_state:
    st.session_state.generated_course = None
if 'qcm_pdf_data' not in st.session_state:
    st.session_state.qcm_pdf_data = None
if 'correction_pdf_data' not in st.session_state:
    st.session_state.correction_pdf_data = None

def check_login_attempts(username):
    now = datetime.now()
    if username in st.session_state.login_attempts:
        attempts = st.session_state.login_attempts[username]
        attempts = [t for t in attempts if now - t < timedelta(hours=1)]
        st.session_state.login_attempts[username] = attempts
        
        if len(attempts) >= 5:
            return False, "Trop de tentatives. Reessayez dans 1 heure."
    return True, ""

def record_failed_attempt(username):
    if username not in st.session_state.login_attempts:
        st.session_state.login_attempts[username] = []
    st.session_state.login_attempts[username].append(datetime.now())

def login_page():
    st.title("🔐 Connexion Sécurisée")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("### Accédez au générateur de QCM")
        
        username = st.text_input("Nom d'utilisateur", key="username")
        password = st.text_input("Mot de passe", type="password", key="password")
        
        if st.button("Se connecter", use_container_width=True):
            can_login, message = check_login_attempts(username)
            
            if not can_login:
                st.error(message)
                return
            
            correct_username = os.getenv("APP_USERNAME")
            correct_password = os.getenv("APP_PASSWORD")
            
            if not correct_username or not correct_password:
                st.error("Configuration manquante")
                return
            
            if username == correct_username and password == correct_password:
                st.session_state.authenticated = True
                st.success("Connexion réussie!")
                time.sleep(0.5)
                st.rerun()
            else:
                record_failed_attempt(username)
                remaining = 5 - len(st.session_state.login_attempts.get(username, []))
                st.error(f"Identifiants incorrects. {remaining} tentatives restantes.")

def main_app():
    st.markdown("""
        <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                    padding: 2rem; border-radius: 10px; margin-bottom: 2rem;'>
            <h1 style='color: white; margin: 0;'>📝 Générateur de QCM Intelligent</h1>
            <p style='color: #e0e0e0; margin: 0.5rem 0 0 0;'>
                Créez des QCM personnalisés à partir de vos documents
            </p>
        </div>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns([6, 1])
    with col2:
        if st.button("🚪 Déconnexion"):
            st.session_state.authenticated = False
            st.session_state.themes = []
            st.session_state.contents = []
            st.session_state.generated_questions = None
            st.session_state.generated_course = None
            st.session_state.qcm_pdf_data = None
            st.session_state.correction_pdf_data = None
            st.rerun()
    
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        st.error("Clé API Mistral non configurée!")
        st.stop()
    
    generator = QCMGenerator(api_key)
    
    st.markdown("### 📤 Étape 1: Chargez vos documents")
    uploaded_files = st.file_uploader(
        "Glissez vos fichiers ici (images ou PDF)",
        type=['png', 'jpg', 'jpeg', 'pdf'],
        accept_multiple_files=True,
        help="Vous pouvez sélectionner plusieurs fichiers"
    )
    
    if uploaded_files:
        st.success(f"{len(uploaded_files)} fichier(s) chargé(s)")
        
        if st.button("🔍 Analyser et extraire les thèmes", type="primary"):
            with st.spinner("Analyse en cours..."):
                try:
                    # Réinitialiser les résultats quand on charge de nouveaux fichiers
                    st.session_state.generated_questions = None
                    st.session_state.generated_course = None
                    st.session_state.qcm_pdf_data = None
                    st.session_state.correction_pdf_data = None
                    
                    st.session_state.contents = generator.extract_content_from_files(uploaded_files)
                    st.session_state.themes = generator.identify_themes(st.session_state.contents)
                    st.success(f"{len(st.session_state.themes)} thème(s) identifié(s)!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur: {str(e)}")
    
    if st.session_state.themes:
        st.markdown("---")
        st.markdown("### 🎯 Étape 2: Sélectionnez les thèmes")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            selected_themes = st.multiselect(
                "Choisissez un ou plusieurs thèmes",
                options=st.session_state.themes,
                default=st.session_state.themes[:3] if len(st.session_state.themes) >= 3 else st.session_state.themes
            )
            
            if st.checkbox("Sélectionner tous les thèmes"):
                selected_themes = st.session_state.themes
        
        with col2:
            num_questions = st.number_input(
                "Nombre de questions",
                min_value=5,
                max_value=50,
                value=10,
                step=5
            )
        
        if selected_themes:
            st.markdown("---")
            st.markdown("### 🚀 Étape 3: Générer les QCM")
            
            if st.button("📄 Générer QCM + Correction", type="primary", use_container_width=True):
                with st.spinner("Génération en cours..."):
                    try:
                        progress_bar = st.progress(0)
                        
                        st.info("Génération des questions...")
                        progress_bar.progress(33)
                        questions = generator.generate_qcm(
                            st.session_state.contents,
                            selected_themes,
                            num_questions
                        )
                        
                        st.info("Génération du cours...")
                        progress_bar.progress(66)
                        course_content = generator.generate_course_content(
                            st.session_state.contents,
                            selected_themes
                        )
                        
                        st.info("Création des PDF...")
                        progress_bar.progress(90)
                        qcm_pdf = generator.create_qcm_pdf(questions, "qcm.pdf")
                        correction_pdf = generator.create_correction_pdf(
                            questions, 
                            course_content, 
                            "correction.pdf"
                        )
                        
                        # Lire les PDF en mémoire
                        with open(qcm_pdf, "rb") as f:
                            st.session_state.qcm_pdf_data = f.read()
                        with open(correction_pdf, "rb") as f:
                            st.session_state.correction_pdf_data = f.read()
                        
                        # Sauvegarder les résultats
                        st.session_state.generated_questions = questions
                        st.session_state.generated_course = course_content
                        
                        # Nettoyer les fichiers temporaires
                        os.remove(qcm_pdf)
                        os.remove(correction_pdf)
                        
                        progress_bar.progress(100)
                        st.success("✅ Génération terminée!")
                        st.rerun()
                        
                    except Exception as e:
                        st.error(f"Erreur: {str(e)}")
            
            # Afficher les résultats s'ils existent
            if st.session_state.generated_questions is not None:
                st.markdown("---")
                st.markdown("### 📥 Téléchargez vos documents")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.download_button(
                        label="📝 Télécharger le QCM",
                        data=st.session_state.qcm_pdf_data,
                        file_name=f"qcm_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="download_qcm"
                    )
                
                with col2:
                    st.download_button(
                        label="📚 Télécharger Correction + Cours",
                        data=st.session_state.correction_pdf_data,
                        file_name=f"correction_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="download_correction"
                    )
                
                # Aperçu des questions
                st.markdown("### 👁️ Aperçu des questions générées")
                with st.expander("Voir toutes les questions", expanded=True):
                    for q in st.session_state.generated_questions:
                        st.markdown(f"**Question {q['numero']} - {q.get('theme', 'Général')}**")
                        st.markdown(f"*{q['question']}*")
                        for opt in q['options']:
                            st.write(f"  {opt}")
                        st.markdown(f"✅ **Réponse:** {q['reponse_correcte']}")
                        with st.expander(f"📖 Explication Q{q['numero']}"):
                            st.write(q['explication'])
                        st.markdown("---")

if not st.session_state.authenticated:
    login_page()
else:
    main_app()