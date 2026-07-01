import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import '../styles/admin.css'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'
const AUTH_STORAGE_KEY = 'hug-admin-token'

const emptyAuthForm = {
  tenantName: '',
  fullName: '',
  email: '',
  password: '',
}

const emptyPatientForm = {
  fullName: '',
  dateOfBirth: '',
}

function AdminPage({ protectedView = false }) {
  const navigate = useNavigate()
  const [authMode, setAuthMode] = useState('login')
  const [authForm, setAuthForm] = useState(emptyAuthForm)
  const [patientForm, setPatientForm] = useState(emptyPatientForm)
  const [authToken, setAuthToken] = useState('')
  const [currentUser, setCurrentUser] = useState(null)
  const [patients, setPatients] = useState([])
  const [loading, setLoading] = useState(false)
  const [authMessage, setAuthMessage] = useState('')
  const [error, setError] = useState('')

  const headers = useMemo(() => {
    return authToken
      ? {
          Authorization: `Bearer ${authToken}`,
        }
      : {}
  }, [authToken])

  const loadDashboard = async (accessToken = authToken) => {
    if (!accessToken) {
      return
    }

    const bearerHeaders = {
      Authorization: `Bearer ${accessToken}`,
    }

    const [meResponse, patientsResponse] = await Promise.all([
      fetch(`${API_URL}/admin/me`, {
        headers: bearerHeaders,
      }),
      fetch(`${API_URL}/admin/patients`, {
        headers: bearerHeaders,
      }),
    ])

    if (!meResponse.ok || !patientsResponse.ok) {
      throw new Error('Não foi possível carregar o painel administrativo.')
    }

    const [meData, patientsData] = await Promise.all([meResponse.json(), patientsResponse.json()])
    setCurrentUser(meData)
    setPatients(patientsData)
  }

  useEffect(() => {
    const storedToken = window.localStorage.getItem(AUTH_STORAGE_KEY)
    if (!storedToken) {
      if (protectedView) {
        navigate('/admin/login', { replace: true })
      }
      return
    }

    setAuthToken(storedToken)
    loadDashboard(storedToken).catch(() => {
      window.localStorage.removeItem(AUTH_STORAGE_KEY)
      setAuthToken('')
      if (protectedView) {
        navigate('/admin/login', { replace: true })
      }
    })
  }, [protectedView, navigate])

  useEffect(() => {
    if (!protectedView && authToken) {
      navigate('/admin', { replace: true })
    }
  }, [protectedView, authToken, navigate])

  const updateAuthField = (field) => (event) => {
    setAuthForm((currentForm) => ({
      ...currentForm,
      [field]: event.target.value,
    }))
  }

  const updatePatientField = (field) => (event) => {
    setPatientForm((currentForm) => ({
      ...currentForm,
      [field]: event.target.value,
    }))
  }

  const handleAuthSubmit = async (event) => {
    event.preventDefault()

    const endpoint = authMode === 'register' ? '/admin/auth/register' : '/admin/auth/login'
    const payload =
      authMode === 'register'
        ? {
            tenant_name: authForm.tenantName.trim(),
            full_name: authForm.fullName.trim(),
            email: authForm.email.trim(),
            password: authForm.password,
          }
        : {
            tenant_name: authForm.tenantName.trim(),
            email: authForm.email.trim(),
            password: authForm.password,
          }

    setLoading(true)
    setError('')
    setAuthMessage('')

    try {
      const response = await fetch(`${API_URL}${endpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => null)
        throw new Error(errorData?.detail || 'Não foi possível autenticar.')
      }

      const data = await response.json()
      window.localStorage.setItem(AUTH_STORAGE_KEY, data.access_token)
      setAuthToken(data.access_token)
      await loadDashboard(data.access_token)
      setAuthMessage(authMode === 'register' ? 'Conta criada com sucesso.' : 'Login realizado com sucesso.')
      setAuthForm(emptyAuthForm)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  const handleCreatePatient = async (event) => {
    event.preventDefault()

    if (!patientForm.fullName.trim() || !authToken) {
      return
    }

    setLoading(true)
    setError('')
    setAuthMessage('')

    try {
      const response = await fetch(`${API_URL}/admin/patients`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...headers,
        },
        body: JSON.stringify({
          full_name: patientForm.fullName.trim(),
          date_of_birth: patientForm.dateOfBirth.trim() || null,
        }),
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => null)
        throw new Error(errorData?.detail || 'Não foi possível criar o paciente.')
      }

      const createdPatient = await response.json()
      setPatients((currentPatients) => [createdPatient, ...currentPatients])
      setPatientForm(emptyPatientForm)
      setAuthMessage('Paciente criado com sucesso.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  const handleLogout = () => {
    window.localStorage.removeItem(AUTH_STORAGE_KEY)
    setAuthToken('')
    setCurrentUser(null)
    setPatients([])
    setAuthMessage('')
    setError('')
    setAuthForm(emptyAuthForm)
    setPatientForm(emptyPatientForm)
  }

  return (
    <main className="admin-page">
      <div className="admin-shell">
        <aside className="admin-rail">
          <div>
            <p className="admin-eyebrow">Admin portal</p>
            <h1>Baby green clinic workspace</h1>
            <p className="rail-copy">
              Um portal separado por permissão para psicólogos com autenticação,
              isolamento por tenant, pacientes, sessões, notas e acompanhamento de critérios.
            </p>
          </div>

          <div className="rail-card">
            <span className="rail-label">API</span>
            <strong>{API_URL}</strong>
          </div>

          <div className="rail-card">
            <span className="rail-label">Tenant</span>
            <strong>{currentUser?.tenant_id || authForm.tenantName || 'Nenhum tenant carregado'}</strong>
          </div>

          <div className="rail-card">
            <span className="rail-label">Status</span>
            <strong>{authToken ? 'Autenticado' : 'Aguardando login'}</strong>
          </div>

          <button type="button" className="ghost-button" onClick={handleLogout} disabled={!authToken}>
            Sair
          </button>
        </aside>

        <section className="admin-content">
          <header className="topbar">
            <div>
              <p className="admin-eyebrow">Psychologist dashboard</p>
              <h2>Patients, sessions and notes</h2>
            </div>
            <span className="admin-status-pill">Multi-tenant ready</span>
          </header>

          {error ? <p className="feedback error">{error}</p> : null}
          {authMessage ? <p className="feedback success">{authMessage}</p> : null}

          {!authToken ? (
            <section className="card auth-card">
              <div className="card-header">
                <div>
                  <p className="admin-eyebrow">Authentication</p>
                  <h3>{authMode === 'register' ? 'Create your clinic account' : 'Sign in to continue'}</h3>
                </div>
                <div className="mode-switcher">
                  <button
                    type="button"
                    className={authMode === 'login' ? 'mode-button active' : 'mode-button'}
                    onClick={() => setAuthMode('login')}
                  >
                    Login
                  </button>
                  <button
                    type="button"
                    className={authMode === 'register' ? 'mode-button active' : 'mode-button'}
                    onClick={() => setAuthMode('register')}
                  >
                    Register
                  </button>
                </div>
              </div>

              <form className="form-grid" onSubmit={handleAuthSubmit}>
                <label>
                  Clinic / tenant name
                  <input
                    value={authForm.tenantName}
                    onChange={updateAuthField('tenantName')}
                    placeholder="Clínica Verde"
                    required
                  />
                </label>

                {authMode === 'register' ? (
                  <label>
                    Full name
                    <input
                      value={authForm.fullName}
                      onChange={updateAuthField('fullName')}
                      placeholder="Dra. Ana Silva"
                      required
                    />
                  </label>
                ) : null}

                <label>
                  Email
                  <input
                    type="email"
                    value={authForm.email}
                    onChange={updateAuthField('email')}
                    placeholder="ana@clinica.com"
                    required
                  />
                </label>

                <label>
                  Password
                  <input
                    type="password"
                    value={authForm.password}
                    onChange={updateAuthField('password')}
                    placeholder="••••••••"
                    required
                  />
                </label>

                <button className="admin-primary-button" type="submit" disabled={loading}>
                  {loading ? 'Processando...' : authMode === 'register' ? 'Create account' : 'Login'}
                </button>
              </form>
            </section>
          ) : (
            <div className="dashboard-grid">
              <section className="card hero-card">
                <div>
                  <p className="admin-eyebrow">Welcome back</p>
                  <h3>{currentUser?.full_name || 'Psychologist'}</h3>
                  <p className="card-copy">
                    The portal is scoped to your tenant. Start by adding patients, then build sessions,
                    notes and evaluation criteria around each case.
                  </p>
                </div>

                <div className="hero-stats">
                  <article>
                    <span>Patients</span>
                    <strong>{patients.length}</strong>
                  </article>
                  <article>
                    <span>Sessions</span>
                    <strong>0</strong>
                  </article>
                  <article>
                    <span>Criteria</span>
                    <strong>0</strong>
                  </article>
                </div>
              </section>

              <section className="card panel-card">
                <div className="card-header">
                  <div>
                    <p className="admin-eyebrow">New patient</p>
                    <h3>Create a patient record</h3>
                  </div>
                </div>

                <form className="form-grid compact" onSubmit={handleCreatePatient}>
                  <label>
                    Full name
                    <input
                      value={patientForm.fullName}
                      onChange={updatePatientField('fullName')}
                      placeholder="Maria Fernanda Lima"
                      required
                    />
                  </label>

                  <label>
                    Date of birth
                    <input
                      value={patientForm.dateOfBirth}
                      onChange={updatePatientField('dateOfBirth')}
                      placeholder="1991-08-15"
                    />
                  </label>

                  <button className="admin-primary-button" type="submit" disabled={loading}>
                    {loading ? 'Saving...' : 'Add patient'}
                  </button>
                </form>
              </section>

              <section className="card panel-card">
                <div className="card-header">
                  <div>
                    <p className="admin-eyebrow">Patients</p>
                    <h3>Tenant-scoped list</h3>
                  </div>
                </div>

                <div className="patient-list">
                  {patients.length === 0 ? (
                    <div className="empty-state">
                      <strong>No patients yet.</strong>
                      <p>Create the first patient record to start sessions and notes.</p>
                    </div>
                  ) : (
                    patients.map((patient) => (
                      <article key={patient.id} className="patient-row">
                        <div>
                          <strong>{patient.full_name}</strong>
                          <p>{patient.status}</p>
                        </div>
                        <span>{new Date(patient.created_at).toLocaleDateString()}</span>
                      </article>
                    ))
                  )}
                </div>
              </section>

              <section className="card panel-card trio-grid">
                <article>
                  <p className="admin-eyebrow">Sessions</p>
                  <h3>Session timeline</h3>
                  <p className="card-copy">Each patient gets a dedicated session history and session notes page.</p>
                </article>
                <article>
                  <p className="admin-eyebrow">Notes</p>
                  <h3>Per patient and per session</h3>
                  <p className="card-copy">Structured notes remain inside the tenant that owns the patient record.</p>
                </article>
                <article>
                  <p className="admin-eyebrow">Criteria</p>
                  <h3>Evolution tracking</h3>
                  <p className="card-copy">Define criteria and score them across sessions to see progress over time.</p>
                </article>
              </section>
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

export default AdminPage
