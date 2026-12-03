// main.js — students will add JavaScript here as features are built

// ------------------------------------------------------------------ //
// "See how it works" video modal (landing page)                       //
// ------------------------------------------------------------------ //

(function () {
    var openBtn = document.getElementById("open-video-modal");
    var modal = document.getElementById("video-modal");
    if (!openBtn || !modal) return;

    var closeBtn = modal.querySelector(".video-modal-close");
    var content = modal.querySelector(".video-modal-content");
    var iframe = modal.querySelector("iframe");

    function openModal() {
        // Load the video only when opened, so it starts fresh each time.
        iframe.src = iframe.dataset.src;
        modal.hidden = false;
        document.body.classList.add("modal-open");
        closeBtn.focus();
    }

    function closeModal() {
        if (modal.hidden) return;
        modal.hidden = true;
        // Clearing the src unloads the player, which stops playback.
        iframe.src = "about:blank";
        document.body.classList.remove("modal-open");
        openBtn.focus();
    }

    openBtn.addEventListener("click", openModal);
    closeBtn.addEventListener("click", closeModal);

    // Clicking the dark overlay (outside the video box) closes the modal.
    modal.addEventListener("click", function (event) {
        if (!content.contains(event.target)) closeModal();
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") closeModal();
    });
})();
