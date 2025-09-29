import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useNavigate } from 'react-router-dom'
import { Button } from './components/ui/button'
import { Input } from './components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs'
import { useAuth } from './contexts/AuthContext'

const loginSchema = z.object({
  email: z.string().email('Invalid email'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
})

const registerSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  email: z.string().email('Invalid email'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
})

type LoginForm = z.infer<typeof loginSchema>
type RegisterForm = z.infer<typeof registerSchema>

export const Auth = () => {
  const [activeTab, setActiveTab] = useState<'login' | 'register'>('login')
  const navigate = useNavigate()
  const { login } = useAuth()

  const loginForm = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  const registerForm = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: '', email: '', password: '' },
  })

  const onLoginSubmit = async (data: LoginForm) => {
    try {
      // Mock login for testing with partial backend (test@example.com / test)
      if (data.email === 'test@example.com' && data.password === 'test') {
        const mockToken = 'mock-jwt-token-for-testing';
        login(mockToken);
        navigate('/dashboard');
        return;
      }
      // Otherwise, attempt real API call (expect fail due to partial backend)
      const token = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      }).then(res => res.ok ? res.json().then(d => d.token) : Promise.reject('Login failed'))
      login(token)
      navigate('/dashboard')
    } catch (error) {
      console.error('Login error:', error)
      // Handle error, e.g., set error state
    }
  }

  const onRegisterSubmit = async (data: RegisterForm) => {
    try {
      const token = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      }).then(res => res.ok ? res.json().then(d => d.token) : Promise.reject('Registration failed'))
      login(token)
      navigate('/dashboard')
    } catch (error) {
      console.error('Register error:', error)
      // Handle error
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <Card className="w-full max-w-md">
        <CardHeader className="space-y-1">
          <CardTitle className="text-2xl">Welcome to DevAgent</CardTitle>
          <CardDescription>
            {activeTab === 'login' ? 'Sign in to your account' : 'Create a new account'}
          </CardDescription>
        </CardHeader>
        <CardContent>
            <Tabs value={activeTab} onValueChange={(v: string) => { if (v === 'login' || v === 'register') setActiveTab(v as 'login' | 'register') }}>
            <TabsList className="grid w-full grid-cols-2">
              <TabsTrigger value="login">Login</TabsTrigger>
              <TabsTrigger value="register">Register</TabsTrigger>
            </TabsList>
            <TabsContent value="login" className="space-y-4 mt-4">
              <form onSubmit={loginForm.handleSubmit(onLoginSubmit)} className="space-y-4">
                <div>
                  <Input placeholder="Email" {...loginForm.register('email')} />
                  {loginForm.formState.errors.email && <p className="text-destructive text-sm">{loginForm.formState.errors.email.message}</p>}
                </div>
                <div>
                  <Input type="password" placeholder="Password" {...loginForm.register('password')} />
                  {loginForm.formState.errors.password && <p className="text-destructive text-sm">{loginForm.formState.errors.password.message}</p>}
                </div>
                <Button type="submit" className="w-full">Login</Button>
              </form>
            </TabsContent>
            <TabsContent value="register" className="space-y-4 mt-4">
              <form onSubmit={registerForm.handleSubmit(onRegisterSubmit)} className="space-y-4">
                <div>
                  <Input placeholder="Name" {...registerForm.register('name')} />
                  {registerForm.formState.errors.name && <p className="text-destructive text-sm">{registerForm.formState.errors.name.message}</p>}
                </div>
                <div>
                  <Input placeholder="Email" {...registerForm.register('email')} />
                  {registerForm.formState.errors.email && <p className="text-destructive text-sm">{registerForm.formState.errors.email.message}</p>}
                </div>
                <div>
                  <Input type="password" placeholder="Password" {...registerForm.register('password')} />
                  {registerForm.formState.errors.password && <p className="text-destructive text-sm">{registerForm.formState.errors.password.message}</p>}
                </div>
                <Button type="submit" className="w-full">Register</Button>
              </form>
            </TabsContent>
          </Tabs>
        </CardContent>
      </Card>
    </div>
  )
}
