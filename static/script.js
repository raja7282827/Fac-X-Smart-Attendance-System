// 🌙 Dark Mode Toggle
const toggle = document.getElementById("themeToggle");

toggle.onclick = () => {
    document.body.classList.toggle("dark");
    toggle.innerText = document.body.classList.contains("dark") ? "☀️" : "🌙";
};


// 💧 Ripple Effect
const buttons = document.querySelectorAll(".ripple");

buttons.forEach(btn => {
    btn.addEventListener("click", function(e) {
        const circle = document.createElement("span");
        circle.classList.add("ripple-effect");

        const x = e.clientX - btn.offsetLeft;
        const y = e.clientY - btn.offsetTop;

        circle.style.left = x + "px";
        circle.style.top = y + "px";

        this.appendChild(circle);

        setTimeout(() => {
            circle.remove();
        }, 600);
    });
});