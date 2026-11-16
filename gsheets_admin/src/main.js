import { mount } from "svelte";
import App from "./App.svelte";

window.mountApp = function mountApp(props) {
    const target = document.getElementById("gsheets-admin");

    if (target) {
        mount(App, {
            target,
            props: props,
        });
    }
}
