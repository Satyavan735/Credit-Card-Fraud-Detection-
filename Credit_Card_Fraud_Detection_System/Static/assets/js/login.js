const all_inputs = document.querySelectorAll(".all_inputs");
all_inputs.forEach(ini => {
    ini.addEventListener("focusout", e => {
        if (e.target.value !== "") {
            let parent = e.currentTarget.parentElement;
            let label = parent.querySelector("label")
            label.style.top = "10px";
            label.style.fontSize = "10px";
        }
    })
})