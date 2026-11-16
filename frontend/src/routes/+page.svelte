<script lang="ts">
    import { Card, Spinner } from "@winkintel/bootstrap-svelte";
    import dayjs from "dayjs";
    import { onMount } from "svelte";
    import { fade } from "svelte/transition";

    class DateState {
        name!: string;
        doneLoading: boolean = $state(false);
        availability: Record<string, boolean> | null = $state(null);
    }

    class AppState {
        doneLoading: boolean | string = $state(false);
        dates: Array<DateState> | null = $state(null);
    }

    let app_state: AppState = $state(new AppState());

    onMount(() => {
        fetch("/api/dates")
            .then((r) => r.json())
            .then((array: Array<string>) => {
                let filterTime = dayjs().subtract(12, "hours");
                return array
                    .map((value: string) => {
                        return {
                            date: dayjs(value),
                            str: value,
                        };
                    })
                    .filter((date) => date.date >= filterTime)
                    .sort((a, b) => a.date.diff(b.date));
            })
            .then((array) =>
                array.map((date) => {
                    let output = new DateState();
                    output.name = date.date.format("DD/MM");
                    output.availability = null;
                    fetch("/api/schedule/" + date.str)
                        .then((r) => r.json())
                        .then(async (json) => {
                            await new Promise((resolve) =>
                                setTimeout(resolve, 1000),
                            );
                            output.availability = json;
                            output.doneLoading = true;
                        })
                        .catch((e) => (output.doneLoading = e.toString()));
                    return output;
                }),
            )
            .then((array) => {
                app_state.dates = array;
                app_state.doneLoading = true;
                console.log("done loading");
                console.log(app_state.doneLoading);
            })
            .catch((e) => {
                app_state.doneLoading = e.toString();
            });
    });
</script>

<div class="flex flex-col p-3 gap-4 h-screen overflow-hidden">
    <h1 class="text-center text-pretty w-full justify-center">Turnos</h1>

    {#if app_state.doneLoading === false}
        <div class="absolute left-1/2 top-1/2 translate-[-50%]" transition:fade>
            <Spinner class="text-2xl" style="width: 5em; height: 5em;" />
        </div>
    {:else if app_state.doneLoading === true}
        <div
            class="flex-1 flex portrait:flex-row landscape:flex-col gap-0 scrollbar-gutter-stable overflow-x-auto"
        >
            {#each app_state.dates as date, i (date.name)}
                <div
                    class="flex gap-1 items-stretch portrait:flex-col landscape:flex-row portrait:min-w-50 landscape:min-h-21"
                    transition:fade|global={{ delay: 150 * i }}
                >
                    <div
                        class="flex-0 text-3xl grid place-items-center portrait:min-h-10 landscape:flex-0 mx-5"
                    >
                        <div>{date.name}</div>
                    </div>
                    <div
                        class="p-3 flex flex-no-wrap scrollbar-none justify-around place-items-center portrait:flex-col landscape:flex-row portrait:flex-8 landscape:flex-4 portrait:overflow-x-hidden portrait:overflow-y-auto landscape:overflow-x-auto landscape:overflow-y-hidden"
                    >
                        {#if date.doneLoading === false}
                            <div class="absolute" transition:fade>
                                <Spinner
                                    class="text-1xl"
                                    style="width: 3em; height: 3em;"
                                />
                            </div>
                        {:else if date.doneLoading === true && date.availability !== null}
                            {#each Object.entries(date.availability) as [time, available], i (time)}
                                <div
                                    class="lg:text-xl flex-0 rounded-xl m-1 p-2 text-center portrait:w-full landscape:max-w-fit landscape:max-h-fit {available
                                        ? 'bg-green-300'
                                        : 'bg-red-500 text-white'}"
                                    transition:fade|global={{
                                        duration: 300,
                                        delay: i * 50,
                                    }}
                                >
                                    {time}
                                </div>
                            {/each}
                        {:else}
                            <div
                                class="flex-1 flex justify-center items-center"
                                transition:fade
                            >
                                <div class="text-2xl text-center text-pretty">
                                    Ocurrió un error al cargar los horarios para
                                    esta fecha.
                                </div>
                            </div>
                        {/if}
                    </div>
                </div>
            {/each}
        </div>
    {:else}
        <div class="flex-1 flex justify-center items-center" transition:fade>
            <div class="text-2xl text-center text-pretty">
                Ocurrió un error al cargar los horarios.
            </div>
        </div>
    {/if}
</div>
