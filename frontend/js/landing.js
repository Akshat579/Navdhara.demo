
document.addEventListener("DOMContentLoaded", () => {
    const languageToggle = document.getElementById("languageToggle");
    const mobileMenu = document.getElementById("mobileMenu");
    const navLinks = document.getElementById("navLinks");
    const navbar = document.querySelector(".navbar");
    let currentLanguage = "en";

    function setLanguage(language) {
        currentLanguage = language;
        document.documentElement.lang = language;
        document.querySelectorAll("[data-en][data-hi]").forEach(element => {
            element.textContent = element.dataset[language];
        });
        if (languageToggle) languageToggle.textContent = language === "en" ? "हिन्दी" : "English";
    }

    languageToggle?.addEventListener("click", () => setLanguage(currentLanguage === "en" ? "hi" : "en"));
    mobileMenu?.addEventListener("click", () => navLinks?.classList.toggle("open"));
    navLinks?.querySelectorAll("a").forEach(link => link.addEventListener("click", () => navLinks.classList.remove("open")));

    const updateNavbar = () => navbar?.classList.toggle("scrolled", window.scrollY > 18);
    updateNavbar();
    window.addEventListener("scroll", updateNavbar, { passive: true });

    const revealTargets = document.querySelectorAll(".intro-section, .platform-heading, .feature-card, .how-visual, .how-copy, .closing-section");
    revealTargets.forEach(element => element.classList.add("reveal-on-scroll"));
    if ("IntersectionObserver" in window) {
        const revealObserver = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    revealObserver.unobserve(entry.target);
                }
            });
        }, { threshold: 0.12, rootMargin: "0px 0px -35px 0px" });
        revealTargets.forEach(element => revealObserver.observe(element));
    } else {
        revealTargets.forEach(element => element.classList.add("is-visible"));
    }
    setLanguage("en");
});

