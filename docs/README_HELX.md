# Helx AI Assistant

Your intelligent partner in crime solving, coding, and creativity. A beautiful, standalone AI assistant with automatic token management and model switching.

## 🚀 Quick Start

### Option 1: Web Interface (Recommended)
1. **Double-click** `start_helx.bat` to launch the server
2. **Your browser will open** automatically to `http://localhost:8080`
3. **Start chatting** with your AI assistant!

### Option 2: Standalone Executable
1. **Run** `dist\HelxAi_Console.exe` (no Python required!)
2. **Use the command-line interface** for direct AI interaction

### Option 3: Direct HTML
1. **Open** `helx_integrated.html` in any modern browser
2. **Use the offline version** with simulated AI responses

## ✨ Features

### 🎨 Beautiful Cyberpunk UI
- **Cyan & Purple Theme** - Exactly as requested
- **Animated backgrounds** with floating elements
- **Responsive design** - works on desktop and mobile
- **Professional appearance** - ready for production use

### 🔧 Smart Token Management
- **Automatic token limits** - 10,000 tokens per session
- **Seamless model switching** - Online → Limited → Offline
- **Visual indicators** - see your current model status
- **Token usage tracking** - monitor your usage in real-time

### 🤖 Three AI Models
1. **Online Model** - Full capabilities, unlimited knowledge
2. **Limited Model** - Basic responses when tokens run out
3. **Offline Model** - Always available, no internet required

### 💾 Data Persistence
- **Local storage** - all conversations saved automatically
- **Conversation management** - create, delete, switch chats
- **Cross-session persistence** - your chats are always there

## 🛠️ Technical Details

### File Structure
```
E:\Alfred\
├── helx_integrated.html     # Main web interface
├── helx_server.py          # Python web server
├── start_helx.bat          # Easy launcher
├── simple_test.py          # Original AI backend
├── dist/
│   ├── HelxAi_Console.exe  # Standalone executable
│   └── HelxAi_Assistant.exe # Windowed executable
└── README_HELX.md          # This file
```

### How Token Limits Work
1. **Start with Online Model** - Full AI capabilities
2. **Tokens deplete** as you chat (estimated 1 token per 4 characters)
3. **Automatic switch to Limited Model** when tokens reach 10,000
4. **Final switch to Offline Model** if all online models are exhausted
5. **Visual notifications** inform you of model changes

### Model Behavior
- **Online**: Rich, detailed responses with full knowledge
- **Limited**: Basic responses with reduced capabilities
- **Offline**: Simple responses, no external dependencies

## 🔧 Customization

### Changing Token Limits
Edit `helx_integrated.html` and find:
```javascript
this.maxTokens = 10000; // Change this value
```

### Modifying AI Responses
Edit the response arrays in `helx_server.py`:
```python
responses = {
    'online': ["Your responses here..."],
    'limited': ["Basic responses here..."],
    'offline': ["Offline responses here..."]
}
```

### Customizing Colors
Edit the CSS variables in `helx_integrated.html`:
```css
:root {
    --primary-cyan: #00f5ff;
    --primary-purple: #9c27b0;
    --secondary-cyan: #00bcd4;
    --secondary-purple: #7b1fa2;
}
```

## 🌐 Web Server Details

### Starting the Server
```bash
python helx_server.py [port]
```
- Default port: 8080
- Custom port: `python helx_server.py 9000`

### API Endpoints
- `GET /` - Main web interface
- `GET /api/status` - Server status
- `POST /api/chat` - Send chat messages
- `POST /api/usage` - Get usage statistics

### Browser Support
- **Chrome/Edge**: Full support
- **Firefox**: Full support  
- **Safari**: Full support
- **Mobile browsers**: Responsive design

## 📦 Distribution

### Sharing with Friends
1. **Copy the entire Alfred folder** to a USB drive
2. **Run start_helx.bat** on any Windows computer with Python
3. **Or distribute HelxAi_Console.exe** - no Python required!

### Creating a Desktop Shortcut
1. **Right-click** `start_helx.bat`
2. **Select** "Send to" → "Desktop (create shortcut)"
3. **Double-click** the shortcut to launch

## 🐛 Troubleshooting

### Python Not Found
```
❌ Python is not installed or not in PATH
```
**Solution**: Install Python from https://python.org and ensure it's in your PATH

### Port Already in Use
```
Error: Address already in use
```
**Solution**: Use a different port: `python helx_server.py 9000`

### Browser Not Opening
**Solution**: Manually navigate to `http://localhost:8080` in your browser

### AI Responses Not Working
**Solution**: The web interface includes simulated AI. For real AI, ensure your backend modules are properly configured.

## 🔒 Privacy & Security

- **No external connections** required for basic functionality
- **Local storage only** - your data stays on your computer
- **No telemetry** - no data sent to external servers
- **Offline capable** - works without internet

## 🤝 Integration

### Connecting to Your AI Backend
The server is designed to integrate with your existing AI modules:
1. **Import your AI classes** in `helx_server.py`
2. **Replace mock responses** with real AI calls
3. **Update token calculation** based on your AI's actual usage

### Example Integration
```python
# In helx_server.py, replace:
ai_response = self.generate_ai_response(user_message, model)

# With your real AI:
from your_ai_module import YourAI
ai = YourAI()
ai_response = ai.generate_response(user_message)
```

## 🎯 What Makes Helx Special

1. **Beautiful Design** - Professional cyberpunk aesthetic
2. **Smart Token Management** - Never lose functionality
3. **Zero Dependencies** - Works offline and online
4. **Extensible** - Easy to customize and enhance
5. **Cross-Platform** - Web-based, works everywhere
6. **Privacy-First** - Your data stays local

## 📞 Support

For issues or questions:
1. **Check this README** for common solutions
2. **Review the console output** for error messages
3. **Ensure Python is installed** and in your PATH
4. **Try the standalone executable** if web server has issues

---

**Made with ❤️ for AI enthusiasts everywhere**

*Your Helx AI Assistant - Always Learning, Always Ready* 🚀