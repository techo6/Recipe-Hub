import os
import smtplib, ssl
import secrets
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity

basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'recipes.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

app.config['JWT_SECRET_KEY'] = 'your-super-secret-key-change-this'
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    reviews = db.relationship('Review', backref='author', lazy=True)
    otp = db.Column(db.String(128), nullable=True)
    otp_expiry = db.Column(db.DateTime, nullable=True)

    def to_json(self):
        return { 'id': self.id, 'username': self.username, 'email': self.email }

class Recipe(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    image_url = db.Column(db.String(200), nullable=True)
    ingredients = db.Column(db.Text, nullable=True)
    instructions = db.Column(db.Text, nullable=True)
    nutrition = db.Column(db.String(200), nullable=True)
    reviews = db.relationship('Review', backref='recipe', lazy=True)

    def to_json(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'image': self.image_url,
            'ingredients': self.ingredients.split('||') if self.ingredients else [],
            'instructions': self.instructions.split('||') if self.instructions else [],
            'nutrition': self.nutrition
        }

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    comment = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipe_id = db.Column(db.Integer, db.ForeignKey('recipe.id'), nullable=False)
    user_username = db.Column(db.String(80), nullable=False)

    def to_json(self):
        return {
            'id': self.id,
            'comment': self.comment,
            'timestamp': self.timestamp.isoformat(),
            'user_id': self.user_id,
            'recipe_id': self.recipe_id,
            'user_username': self.user_username
        }

def send_reset_email(user_email, otp_code):
    smtp_email = os.environ.get("SMTP_EMAIL")
    smtp_password = os.environ.get("SMTP_PASSWORD")
    if not smtp_email or not smtp_password:
        print("Error: SMTP_EMAIL or SMTP_PASSWORD environment variables not set.")
        return False
    message = f"""Subject: Your Password Reset OTP..."""
    context = ssl.create_default_context()
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(smtp_email, smtp_password)
            server.sendmail(smtp_email, user_email, message)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    if not username or not email or not password:
        return jsonify({'error': 'Missing required fields'}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already exists'}), 400
    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    new_user = User(username=username, email=email, password_hash=hashed_password)
    try:
        db.session.add(new_user)
        db.session.commit()
        return jsonify({'message': 'User created successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error': 'Missing username or password'}), 400
    user = User.query.filter_by(username=username).first()
    if user and bcrypt.check_password_hash(user.password_hash, password):
        access_token = create_access_token(identity={'id': user.id, 'username': user.username})
        return jsonify(access_token=access_token, username=user.username)
    else:
        return jsonify({'error': 'Invalid username or password'}), 401
    
@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json()
    email = data.get('email')
    if not email:
        return jsonify({'error': 'Email is required'}), 400
    user = User.query.filter_by(email=email).first()
    if user:
        otp = str(secrets.randbelow(900000) + 100000)
        user.otp = bcrypt.generate_password_hash(otp).decode('utf-8')
        user.otp_expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
        try:
            db.session.commit()
            email_sent = send_reset_email(user.email, otp)
            if not email_sent:
                 return jsonify({'error': 'Failed to send email. Check server configuration.'}), 500
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500
    return jsonify({'message': 'If an account with this email exists, an OTP has been sent.'}), 200

@app.route('/api/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json()
    email = data.get('email')
    otp = data.get('otp')
    new_password = data.get('new_password')
    if not email or not otp or not new_password:
        return jsonify({'error': 'Email, OTP, and new password are required'}), 400
    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({'error': 'Invalid email or OTP'}), 400
    if not user.otp or not user.otp_expiry:
        return jsonify({'error': 'No pending password reset'}), 400
    if datetime.now(timezone.utc) > user.otp_expiry:
        return jsonify({'error': 'OTP has expired'}), 400
    if bcrypt.check_password_hash(user.otp, otp):
        user.password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
        user.otp = None
        user.otp_expiry = None
        try:
            db.session.commit()
            return jsonify({'message': 'Password reset successfully. Please log in.'}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500
    else:
        return jsonify({'error': 'Invalid email or OTP'}), 400

@app.route('/api/recipes', methods=['GET'])
def get_all_recipes():
    try:
        recipes = Recipe.query.all()
        return jsonify([recipe.to_json() for recipe in recipes])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/<int:id>', methods=['GET'])
def get_recipe(id):
    try:
        recipe = Recipe.query.get(id)
        if recipe:
            return jsonify(recipe.to_json())
        else:
            return jsonify({'error': 'Recipe not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/<int:recipe_id>/reviews', methods=['GET'])
def get_reviews(recipe_id):
    try:
        reviews = Review.query.filter_by(recipe_id=recipe_id).order_by(Review.timestamp.desc()).all()
        return jsonify([review.to_json() for review in reviews])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/<int:recipe_id>/review', methods=['POST'])
@jwt_required()
def post_review(recipe_id):
    try:
        current_user = get_jwt_identity()
        user_id = current_user['id']
        user_username = current_user['username']
        
        data = request.get_json()
        comment = data.get('comment')

        if not comment:
            return jsonify({'error': 'Comment cannot be empty'}), 400

        recipe = Recipe.query.get(recipe_id)
        if not recipe:
            return jsonify({'error': 'Recipe not found'}), 404
        
        new_review = Review(
            comment=comment,
            user_id=user_id,
            recipe_id=recipe_id,
            user_username=user_username
        )
        
        db.session.add(new_review)
        db.session.commit()
        
        return jsonify(new_review.to_json()), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/add-initial-recipes', methods=['POST'])
def add_initial_recipes():
    try:
        if Recipe.query.count() > 0:
            return jsonify({'message': 'Database already has recipes'}), 400
        initial_data = [
            {
        "title": "Chicken Tikka Masala",
        "description": "A crowd-pleasing curry with tender, marinated chicken in a rich, creamy tomato sauce.",
        "image_url": "chiken.jpeg",
        "ingredients": "500g boneless chicken, cubed||1 cup plain yogurt||1 tbsp ginger-garlic paste||1 tsp turmeric||1 tsp cumin||2 tbsp vegetable oil||1 large onion, chopped||2 cups tomato puree||1 cup heavy cream||Garam masala and cilantro for garnish",
        "instructions": "Marinate chicken in yogurt, ginger-garlic paste, and spices for at least 1 hour.||Grill or pan-sear the chicken until lightly charred. Set aside.||In a large pan, heat oil and sauté onions until golden.||Add tomato puree and cook for 10 minutes until the sauce thickens.||Stir in the heavy cream and grilled chicken. Simmer for 15-20 minutes.||Garnish with garam masala and fresh cilantro before serving.",
        "nutrition": "Approx. 450 calories, 30g protein, 25g fat, 20g carbs per serving."
    },
    {
        "title": "Palak Paneer",
        "description": "A classic vegetarian dish made with spinach and Indian cottage cheese.",
        "image_url": "palak.jpg",
        "ingredients": "400g spinach, blanched||250g paneer, cubed||1 tbsp ghee or oil||1 tsp cumin seeds||1 onion, finely chopped||1 tbsp ginger-garlic paste||2 tomatoes, pureed||1/2 cup cream||Salt to taste",
        "instructions": "Blend the blanched spinach to a smooth paste.||In a pan, heat ghee and add cumin seeds. Once they splutter, add onions and sauté until golden.||Add ginger-garlic paste and tomato puree. Cook until oil separates.||Add the spinach paste, salt, and cook for 5 minutes.||Stir in the cream and paneer cubes. Simmer gently for 2-3 minutes.||Serve hot with naan or roti.",
        "nutrition": "Approx. 300 calories, 15g protein, 22g fat, 10g carbs per serving."
    },
    {
        "title": "Chana Masala",
        "description": "A popular and delicious vegan curry made with chickpeas in a spicy onion-tomato gravy.",
        "image_url": "chana.jpg",
        "ingredients": "2 cups boiled chickpeas||2 tbsp oil||1 bay leaf||1 large onion, finely chopped||1 tbsp ginger-garlic paste||2 large tomatoes, pureed||1 tbsp chana masala powder||1 tsp red chili powder||1/2 tsp turmeric powder||Juice of 1/2 lemon",
        "instructions": "Heat oil in a pan. Add bay leaf and chopped onions. Sauté until golden brown.||Add ginger-garlic paste and cook for a minute.||Add tomato puree and all spice powders (chana masala, chili, turmeric). Cook until the gravy thickens.||Add the boiled chickpeas and 1 cup of water. Simmer for 15 minutes.||Stir in the lemon juice and garnish with fresh cilantro.||Serve with rice or bhature.",
        "nutrition": "Approx. 350 calories, 12g protein, 10g fat, 50g carbs per serving."
    },
    {
                "title": "Butter Chicken (Murgh Makhani)",
                "description": "A world-famous creamy, tangy, and sweet curry with tender grilled chicken.",
                "image_url": "butter-chicken.jpeg",
                "ingredients": "500g boneless chicken||1 cup yogurt||1 tbsp ginger-garlic paste||1 tsp red chili powder||1/2 tsp turmeric||100g butter||1 large onion, pureed||2 cups tomato puree||1 cup heavy cream||1 tbsp garam masala||Salt to taste",
                "instructions": "Marinate chicken in yogurt and spices for 1 hour. Grill or pan-fry chicken until cooked. Set aside.||Melt butter in a pan, add onion puree and cook until golden.||Add tomato puree and cook for 10 minutes.||Stir in cream, garam masala, and salt.||Add the cooked chicken and simmer for 5-10 minutes.||Garnish with a swirl of cream and cilantro.",
                "nutrition": "Approx. 500 calories, 30g protein, 40g fat, 15g carbs per serving."
            },
            {
                "title": "Aloo Gobi",
                "description": "A classic vegetarian stir-fry (or dry curry) made with potatoes, cauliflower, and fragrant spices.",
                "image_url": "aloo-gobi.jpeg",
                "ingredients": "1 medium cauliflower, cut into florets||2 large potatoes, cubed||2 tbsp oil||1 tsp cumin seeds||1 onion, finely chopped||1 tbsp ginger-garlic paste||1 tsp turmeric powder||1 tsp coriander powder||1/2 tsp red chili powder||1 tomato, chopped||Salt to taste",
                "instructions": "Heat oil in a pan, add cumin seeds.||When they splutter, add onion and sauté until golden.||Add ginger-garlic paste and cook for 1 minute.||Add potatoes, cauliflower, turmeric, coriander, chili powder, and salt.||Stir well to coat, then cover and cook on low heat for 15-20 minutes, stirring occasionally.||Add chopped tomato and cook for another 5 minutes until vegetables are tender.||Garnish with fresh cilantro.",
                "nutrition": "Approx. 200 calories, 5g protein, 10g fat, 25g carbs per serving."
            },
            {
                "title": "Dal Makhani",
                "description": "A rich and creamy lentil stew made with whole black lentils (urad dal), butter, and cream.",
                "image_url": "dal-makhani.jpeg",
                "ingredients": "1 cup whole black lentils (urad dal)||1/4 cup red kidney beans (rajma)||2 tbsp ghee or butter||1 tsp cumin seeds||1 onion, finely chopped||1 tbsp ginger-garlic paste||1 cup tomato puree||1 tsp red chili powder||1/4 cup heavy cream||Salt to taste",
                "instructions": "Wash and soak lentils and kidney beans overnight.||Pressure cook the lentils and beans until very soft (about 30-40 minutes). Mash slightly.||In a separate pan, heat ghee and add cumin seeds.||Add onion and sauté until golden. Add ginger-garlic paste and tomato puree.||Cook until the masala thickens and oil separates. Add chili powder and salt.||Pour this masala mixture into the cooked lentils.||Simmer on low heat for at least 30 minutes.||Stir in the heavy cream and a spoonful of butter before serving.",
                "nutrition": "Approx. 350 calories, 15g protein, 20g fat, 30g carbs per serving."
            }
        ]
        for r in initial_data:
            new_recipe = Recipe(title=r['title'], description=r['description'], image_url=r['image_url'], ingredients=r['ingredients'], instructions=r['instructions'], nutrition=r['nutrition'])
            db.session.add(new_recipe)
        db.session.commit()
        return jsonify({'message': f'Successfully added {len(initial_data)} recipes'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)