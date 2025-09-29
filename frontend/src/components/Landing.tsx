import React from 'react'
import { Button } from './ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card'
import { ArrowRight, Bot, Code, Users, Zap } from 'lucide-react'
import { Link } from 'react-router-dom'

const Landing = () => {
  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 dark:from-gray-900 dark:to-gray-800">
      <header className="px-4 py-6 border-b bg-background/95 backdrop-blur">
        <div className="max-w-7xl mx-auto flex justify-between items-center">
          <h1 className="text-2xl font-bold">DevAgent</h1>
          <div className="space-x-4">
            <Link to="/login">
              <Button variant="outline">Login</Button>
            </Link>
            <Link to="/app">
              <Button>Start Building</Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-16">
        <section className="text-center mb-20">
          <h2 className="text-5xl font-bold mb-6">AI-Powered Development Environment</h2>
          <p className="text-xl text-muted-foreground mb-8 max-w-2xl mx-auto">Build, collaborate, and deploy with the power of AI at your fingertips. Inspired by the best in modern dev tools.</p>
          <div className="space-x-4">
            <Link to="/app">
              <Button size="lg" className="text-lg">
                Get Started <ArrowRight className="ml-2 h-5 w-5" />
              </Button>
            </Link>
            <Button variant="outline" size="lg" className="text-lg">
              Watch Demo
            </Button>
          </div>
        </section>

        <section className="grid md:grid-cols-4 gap-8 mb-20">
          <Card>
            <CardHeader>
              <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center mb-4">
                <Bot className="h-6 w-6 text-primary" />
              </div>
              <CardTitle>AI Assistance</CardTitle>
            </CardHeader>
            <CardContent>
              <CardDescription>Chat with AI to generate code, debug, and optimize your projects in real-time.</CardDescription>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center mb-4">
                <Code className="h-6 w-6 text-primary" />
              </div>
              <CardTitle>Monaco Editor</CardTitle>
            </CardHeader>
            <CardContent>
              <CardDescription>Professional code editing with syntax highlighting, auto-complete, and live preview.</CardDescription>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center mb-4">
                <Users className="h-6 w-6 text-primary" />
              </div>
              <CardTitle>Real-time Collab</CardTitle>
            </CardHeader>
            <CardContent>
              <CardDescription>Invite team members and collaborate on code with live updates and chat.</CardDescription>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center mb-4">
                <Zap className="h-6 w-6 text-primary" />
              </div>
              <CardTitle>Fast & Responsive</CardTitle>
            </CardHeader>
            <CardContent>
              <CardDescription>Microfrontend architecture for lightning-fast loads and seamless scalability.</CardDescription>
            </CardContent>
          </Card>
        </section>

        <section className="text-center mb-20">
          <h2 className="text-3xl font-bold mb-6">Ready to Build Something Amazing?</h2>
          <p className="text-lg text-muted-foreground mb-8">Join thousands of developers using DevAgent to create the future.</p>
          <Link to="/app">
            <Button size="lg" className="text-lg">
              Start Free Trial <ArrowRight className="ml-2 h-5 w-5" />
            </Button>
          </Link>
        </section>
      </main>

      <footer className="border-t bg-background/50 py-8">
        <div className="max-w-7xl mx-auto px-4 text-center text-muted-foreground">
          <p>&copy; 2024 DevAgent. Built with ❤️ for developers.</p>
        </div>
      </footer>
    </div>
  )
}

export default Landing
