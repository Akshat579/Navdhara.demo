

document.addEventListener("DOMContentLoaded", function () {

    const API_URL = "http://127.0.0.1:8000";

    const loginTab = document.getElementById("loginTab");
    const signupTab = document.getElementById("signupTab");

    const loginForm = document.getElementById("loginForm");
    const signupForm = document.getElementById("signupForm");

    const heading = document.getElementById("authHeading");
    const subtitle = document.getElementById("authSubtitle");

    const loginMessage = document.getElementById("loginMessage");
    const signupMessage = document.getElementById("signupMessage");

    // ---------------- TAB SWITCHING ----------------

    function showLogin() {
        loginForm.hidden = false;
        signupForm.hidden = true;

        loginTab.classList.add("active");
        signupTab.classList.remove("active");

        heading.textContent = "Welcome back.";
        subtitle.textContent =
            "Sign in to continue managing your farm.";

        loginMessage.textContent = "";
        signupMessage.textContent = "";
    }

    function showSignup() {
        loginForm.hidden = true;
        signupForm.hidden = false;

        loginTab.classList.remove("active");
        signupTab.classList.add("active");

        heading.textContent = "Start your journey.";
        subtitle.textContent =
            "Create your account and bring your farm online.";

        loginMessage.textContent = "";
        signupMessage.textContent = "";
    }

    loginTab.addEventListener("click", showLogin);
    signupTab.addEventListener("click", showSignup);

    document.querySelectorAll(".switch-signup").forEach(button => {
        button.addEventListener("click", showSignup);
    });

    document.querySelectorAll(".switch-login").forEach(button => {
        button.addEventListener("click", showLogin);
    });


    // ---------------- SHOW / HIDE PASSWORD ----------------

    document.querySelectorAll(".show-password").forEach(button => {

        button.addEventListener("click", function () {

            const input = document.getElementById(
                this.dataset.target
            );

            const showing = input.type === "text";

            input.type = showing ? "password" : "text";
            this.textContent = showing ? "Show" : "Hide";
        });

    });


    // ---------------- MESSAGE HELPER ----------------

    function showMessage(element, message, success = false) {
        element.textContent = message;

        element.style.color = success
            ? "#287a48"
            : "#c0392b";
    }


    // ---------------- API RESPONSE HELPER ----------------

    async function apiRequest(endpoint, data) {

        const response = await fetch(`${API_URL}${endpoint}`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });

        let result;

        try {
            result = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }

        if (!response.ok) {
            throw new Error(
                result.detail || "Something went wrong. Please try again."
            );
        }

        return result;
    }


   

    // ---------------- SAVE LOGIN SESSION ----------------

function saveSession(result, farmFallback = null) {

    sessionStorage.setItem(
        "navdhara_token",
        result.access_token
    );

    sessionStorage.setItem(
        "navdhara_user",
        JSON.stringify(result.user)
    );

    // Prefer backend farm data, fill missing fields from signup.
    const farmData = {
        ...(farmFallback || {}),
        ...(result.farm || {})
    };

    if (Object.keys(farmData).length > 0) {
        sessionStorage.setItem(
            "navdhara_farm",
            JSON.stringify(farmData)
        );
    }
}


    // ---------------- REDIRECT ----------------

    function openDashboard() {
    // Every Navdhara role enters through the same application workspace.
    window.location.replace("dashboard.html");
}


    // ---------------- FORGOT PASSWORD ----------------

    document.getElementById("forgotPassword")
        .addEventListener("click", function () {

            const email =
                document.getElementById("loginEmail").value.trim();

            if (!email) {
                showMessage(
                    loginMessage,
                    "Please enter your email address first."
                );
                return;
            }

            showMessage(
                loginMessage,
                "Password recovery is not connected yet. We'll add it next."
            );

        });


    // ---------------- LOGIN ----------------

    loginForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        loginMessage.textContent = "";

        const submitButton =
            loginForm.querySelector(".submit-button");

        const originalText = submitButton.innerHTML;

        const email =
            document.getElementById("loginEmail").value.trim();

        const password =
            document.getElementById("loginPassword").value;

        submitButton.disabled = true;
        submitButton.textContent = "Signing in...";

        try {

            const result = await apiRequest("/auth/login", {
                email: email,
                password: password
            });

            saveSession(result);

            showMessage(
                loginMessage,
                "Login successful! Opening your farm...",
                true
            );

           setTimeout(() => {
    openDashboard();
}, 700);

        } catch (error) {

            showMessage(loginMessage, error.message);

        } finally {

            submitButton.disabled = false;
            submitButton.innerHTML = originalText;

        }

    });


    // ---------------- SIGNUP ----------------

    signupForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        signupMessage.textContent = "";

        const submitButton =
            signupForm.querySelector(".submit-button");

        const originalText = submitButton.innerHTML;

        const password =
            document.getElementById("signupPassword").value;

        const phone =
            document.getElementById("phone").value.trim();

        if (password.length < 8) {
            showMessage(
                signupMessage,
                "Password must contain at least 8 characters."
            );
            return;
        }

        if (!/^[0-9]{10}$/.test(phone)) {
            showMessage(
                signupMessage,
                "Please enter a valid 10-digit mobile number."
            );
            return;
        }

        if (!document.getElementById("agreeTerms").checked) {
            showMessage(
                signupMessage,
                "Please accept the Terms of Service and Privacy Policy."
            );
            return;
        }

        // Convert the selected farm-size range into an integer.
        const cowCountMap = {
            "1-10": 5,
            "11-50": 30,
            "51-100": 75,
            "101-500": 300,
            "500+": 500
        };

        const selectedCount =
            document.getElementById("cowCount").value;

        const cowCount = cowCountMap[selectedCount];

        if (cowCount === undefined) {
            showMessage(
                signupMessage,
                "Please select your farm size."
            );
            return;
        }

        const registrationData = {

            full_name:
                document.getElementById("fullName").value.trim(),

            email:
                document.getElementById("signupEmail").value.trim(),

            phone: phone,

            password: password,

            farm_name:
                document.getElementById("farmName").value.trim(),

            farm_location:
                document.getElementById("farmLocation").value.trim(),

            cow_count: cowCount

        };

        submitButton.disabled = true;
        submitButton.textContent = "Creating your account...";

        try {

            const result = await apiRequest(
                "/auth/register",
                registrationData
            );

            saveSession(result, {
    farm_name: registrationData.farm_name,
    farm_location: registrationData.farm_location,
    cow_count: registrationData.cow_count
});

            showMessage(
                signupMessage,
                "Your farm account has been created! Welcome to Navdhara.",
                true
            );

            setTimeout(() => {
    window.location.href = "onboarding.html";
}, 1000);

        } catch (error) {

            showMessage(signupMessage, error.message);

        } finally {

            submitButton.disabled = false;
            submitButton.innerHTML = originalText;

        }

    });

    // Open signup mode when arriving from the landing page.
const landingParams = new URLSearchParams(window.location.search);

if (landingParams.get("mode") === "signup") {
    showSignup();
}

});

