// Counts the profile total up from zero. The server already rendered the final
// value, so nothing is lost if this does not run.
(function () {
    var el = document.querySelector("[data-count-to]");
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    var target = Number(el.dataset.countTo);
    var finalText = el.textContent;
    var start = null;

    function frame(now) {
        if (start === null) start = now;
        var progress = Math.min((now - start) / 500, 1);
        if (progress === 1) {
            el.textContent = finalText;
            return;
        }
        var eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = "₹" + (target * eased).toLocaleString("en-US", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
        requestAnimationFrame(frame);
    }

    requestAnimationFrame(frame);
})();
