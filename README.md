# APPtitude - Mental Math Practice

APPtitude is an interactive web application designed to help students improve their mental math skills through adaptive practice challenges. The app provides a dynamic learning experience with questions that adapt to the user's skill level.

## Features

- 5 difficulty levels (Easy to Hard)
- Interactive test mechanics
- Real-time feedback and explanations
- Timer functionality
- Progress tracking
- Adaptive question generation using AI
- Comprehensive error handling

## Technical Stack

- App framework: Python, Streamlit
- AI Integration: X.AI Grok API and Google Gemini API

## Setup

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set up environment variables:
   - Create a `.env` file
   - Add at least one API key: `XAI_API_KEY=your_api_key_here` and/or `GEMINI_API_KEY=your_api_key_here`
   - Optional: set `XAI_MODEL` or `GEMINI_MODEL` to use a different model

4. Run the application:
   ```bash
   streamlit run app.py
   ```

5. Run the tests:
   ```bash
   python -m unittest discover tests
   ```

## Deployment

The application is configured for deployment on Render.com:

1. Push code to GitHub
2. Create a new Web Service on Render
3. Connect your repository
4. Add environment variables (`XAI_API_KEY` and/or `GEMINI_API_KEY`)
5. Deploy

## License

MIT License - Feel free to use and modify for your needs!
