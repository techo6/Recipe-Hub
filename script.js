// This is your "database" of recipes.
// In a real project, this data would come from a backend server.
// I'm adding 3. You can add all 50 in this exact same format.

// This code runs when the entire page is loaded


// --- Homepage Logic ---
// --- Back to Top Button Logic ---
function initBackToTop() {
    const backToTopButton = document.getElementById('back-to-top');

    if (backToTopButton) {
        // Show button on scroll
        window.addEventListener('scroll', () => {
            if (window.scrollY > 300) {
                backToTopButton.classList.add('show');
            } else {
                backToTopButton.classList.remove('show');
            }
        });

        // Smooth scroll to top on click
        backToTopButton.addEventListener('click', (e) => {
            e.preventDefault();
            window.scrollTo({
                top: 0,
                behavior: 'smooth'
            });
        });
    }
}

function initHomepage() {
    const grid = document.getElementById('recipe-grid');
    const searchBar = document.getElementById('search-bar');

    // Fetch all recipes from our new backend
    fetch('http://127.0.0.1:5000/api/recipes')
        .then(response => response.json())
        .then(recipes => {
            // We got the recipes! Now display them.
            displayRecipes(recipes);

            // Add search bar logic *after* data is loaded
            searchBar.addEventListener('keyup', (e) => {
                const searchTerm = e.target.value.toLowerCase();
                const filteredRecipes = recipes.filter(recipe => {
                    return recipe.title.toLowerCase().includes(searchTerm) ||
                           recipe.description.toLowerCase().includes(searchTerm);
                });
                displayRecipes(filteredRecipes);
            });
        })
        .catch(error => {
            console.error('Error fetching recipes:', error);
            grid.innerHTML = '<p>Error loading recipes. Is the Python server running?</p>';
        });
}

function displayRecipes(recipes) {
    const grid = document.getElementById('recipe-grid');
    const feedback = document.getElementById('search-feedback'); // Get feedback div

    grid.innerHTML = ''; // Clear existing recipes
    feedback.innerHTML = ''; // Clear old feedback

    if (recipes.length === 0) {
        feedback.innerHTML = '<p>No recipes found matching your search.</p>';
        return;
    }

    // ------------------ THE FIX IS HERE ------------------
    // We must add "(recipe, index)" to get the index number (0, 1, 2, ...)
    recipes.forEach((recipe, index) => {
        const card = document.createElement('div');
        card.className = 'recipe-card';

        // This line now works because 'index' is defined
        card.style.animation = `fadeIn 0.5s ease forwards ${index * 0.1}s`;

        card.innerHTML = `
            <img src="${recipe.image}" alt="${recipe.title}">
            <div class="recipe-card-content">
                <h3>${recipe.title}</h3>
                <p>${recipe.description}</p>
                <a href="recipe.html?id=${recipe.id}" class="btn">View Recipe</a>
            </div>
        `;
        grid.appendChild(card);
    });
}

// --- Recipe Page Logic ---
function initRecipePage() {
    const urlParams = new URLSearchParams(window.location.search);
    const recipeId = parseInt(urlParams.get('id'));
    
    // 1. Fetch the recipe details
    fetch(`http://127.0.0.1:5000/api/recipes/${recipeId}`)
        .then(response => response.json())
        .then(recipe => {
            // ... (all the code to fill in recipe details stays the same) ...
            document.getElementById('recipe-title').textContent = recipe.title;
            document.getElementById('recipe-image').src = recipe.image;
            document.getElementById('recipe-image').alt = recipe.title;
            document.getElementById('recipe-nutrition').textContent = recipe.nutrition;
            
            const ingredientsList = document.getElementById('recipe-ingredients');
            ingredientsList.innerHTML = '';
            recipe.ingredients.forEach(item => {
                const li = document.createElement('li');
                li.textContent = item;
                ingredientsList.appendChild(li);
            });

            const instructionsDiv = document.getElementById('recipe-instructions');
            instructionsDiv.innerHTML = '';
            recipe.instructions.forEach(step => {
                const p = document.createElement('div');
                p.textContent = step;
                instructionsDiv.appendChild(p);
            });
        })
        .catch(error => {
            console.error('Error fetching recipe:', error);
            document.getElementById('recipe-details').innerHTML = '<h1>Error loading recipe.</h1>';
        });

    // 2. Fetch the reviews for this recipe
    fetch(`http://127.0.0.1:5000/api/recipes/${recipeId}/reviews`)
        .then(response => response.json())
        .then(reviews => {
            reviews.forEach(review => addReview(review, false)); // Add existing reviews without animation
        })
        .catch(error => console.error('Error fetching reviews:', error));

    // 3. Handle the review form submission
    const reviewForm = document.getElementById('review-form');
    const reviewNameInput = document.getElementById('review-name');
    
    // Show/hide review form based on login
    const token = localStorage.getItem('token');
    if (token) {
        reviewNameInput.value = localStorage.getItem('username');
        reviewNameInput.readOnly = true;
    } else {
        // User is not logged in, disable form
        reviewForm.innerHTML = '<p>You must be <a href="login.html">logged in</a> to post a review.</p>';
        return; // Stop the function if not logged in
    }

    reviewForm.addEventListener('submit', async (e) => {
        e.preventDefault(); 
        if (!token) return;

        const comment = document.getElementById('review-comment').value;

        try {
            const response = await fetch(`http://127.0.0.1:5000/api/recipes/${recipeId}/review`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}` // Send the user's token!
                },
                body: JSON.stringify({ comment })
            });

            const newReview = await response.json();

            if (!response.ok) {
                throw new Error(newReview.error || 'Failed to post review');
            }

            addReview(newReview, true); // Add new review with animation
            reviewForm.reset(); // Clear the form
            reviewNameInput.value = localStorage.getItem('username'); // Re-fill username

        } catch (error) {
            alert(error.message); // Use the simple alert for errors
        }
    });
}

function addReview(review, isNew) {
    const reviewList = document.getElementById('review-list');
    
    const reviewItem = document.createElement('div');
    reviewItem.className = 'review-item';
    
    reviewItem.innerHTML = `
        <strong>${review.user_username} says:</strong>
        <p>${review.comment}</p>
    `;
    
    // Add fade-in animation for new reviews
    if (isNew) {
        reviewItem.style.animation = "fadeIn 0.5s ease forwards";
    }
    
    reviewList.prepend(reviewItem);
}
// --- Forgot Password Page Logic ---
function initForgotPasswordPage() {
    const form = document.getElementById('forgot-password-form');
    const messageEl = document.getElementById('message');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        messageEl.textContent = 'Sending...';
        messageEl.style.color = 'black';
        
        const email = document.getElementById('email').value;

        try {
            const response = await fetch('http://127.0.0.1:5000/api/forgot-password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Something went wrong');
            }

            messageEl.textContent = data.message;
            messageEl.style.color = 'green';
            
            // Redirect to the reset page, passing the email in the URL
            setTimeout(() => {
                window.location.href = `reset-password.html?email=${encodeURIComponent(email)}`;
            }, 2000);

        } catch (error) {
            messageEl.textContent = error.message;
            messageEl.style.color = 'red';
        }
    });
}

// --- Reset Password Page Logic ---
function initResetPasswordPage() {
    const form = document.getElementById('reset-password-form');
    const emailInput = document.getElementById('email');
    const messageEl = document.getElementById('message');

    // Get email from URL and pre-fill the form
    const urlParams = new URLSearchParams(window.location.search);
    const email = urlParams.get('email');
    if (email) {
        emailInput.value = email;
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        messageEl.textContent = 'Resetting...';
        messageEl.style.color = 'black';

        const otp = document.getElementById('otp').value;
        const new_password = document.getElementById('new_password').value;

        try {
            const response = await fetch('http://127.0.0.1:5000/api/reset-password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: emailInput.value, otp, new_password })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Failed to reset password');
            }

            messageEl.textContent = data.message;
            messageEl.style.color = 'green';

            setTimeout(() => {
                window.location.href = 'login.html';
            }, 2000);

        } catch (error) {
            messageEl.textContent = error.message;
            messageEl.style.color = 'red';
        }
    });
}
// --- Login Page Logic ---
function initLoginPage() {
    const loginForm = document.getElementById('login-form');
    const messageEl = document.getElementById('login-message');

    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        messageEl.textContent = '';

        const username = document.getElementById('username').value;
        const password = document.getElementById('password').value;

        try {
            const response = await fetch('http://127.0.0.1:5000/api/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Login failed');
            }

            // Save login status in the browser
            localStorage.setItem('token', data.access_token);
            localStorage.setItem('username', data.username);

            // Redirect to homepage
            window.location.href = 'index.html';

        } catch (error) {
            messageEl.textContent = error.message;
            messageEl.style.color = 'red';
        }
    });
}

// --- Global Logic (for all pages) ---

function updateLoginLink() {
    const loginLink = document.getElementById('login-link');
    if (!loginLink) return; 

    if (localStorage.getItem('token')) { // Check for 'token'
        loginLink.textContent = 'Logout';
        loginLink.href = '#';
        loginLink.onclick = (e) => {
            e.preventDefault();
            localStorage.removeItem('token');
            localStorage.removeItem('username');
            updateLoginLink(); // Update the link text back to 'Login'
            window.location.href = 'index.html'; 
        };
    } else {
        loginLink.textContent = 'Login';
        loginLink.href = 'login.html';
        loginLink.onclick = null;
    }
}
function initRegisterPage() {
    const registerForm = document.getElementById('register-form');
    const messageEl = document.getElementById('register-message');

    registerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        messageEl.textContent = ''; // Clear previous messages

        const username = document.getElementById('username').value;
        const email = document.getElementById('email').value;
        const password = document.getElementById('password').value;

        try {
            const response = await fetch('http://127.0.0.1:5000/api/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, email, password })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Something went wrong');
            }

            messageEl.textContent = 'Registration successful! Redirecting to login...';
            messageEl.style.color = 'green';

            setTimeout(() => {
                window.location.href = 'login.html';
            }, 2000);

        } catch (error) {
            messageEl.textContent = error.message;
            messageEl.style.color = 'red';
        }
    });
}
document.addEventListener('DOMContentLoaded', () => {
    // Check which page we are on
    if (document.body.querySelector('#recipe-grid')) {
        initHomepage();
    }
    if (document.body.querySelector('#recipe-details')) {
        initRecipePage();
    }
    if (document.body.querySelector('#login-form')) {
        initLoginPage();
    }
    if (document.body.querySelector('#register-form')) {
        initRegisterPage();
    }
    if (document.body.querySelector('#forgot-password-form')) {
        initForgotPasswordPage();
    }
    if (document.body.querySelector('#reset-password-form')) {
        initResetPasswordPage();
    }
    
    updateLoginLink();
    initBackToTop();
});