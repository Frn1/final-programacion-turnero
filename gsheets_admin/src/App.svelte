<script lang="ts">
    import equal from "fast-deep-equal";
    import "./layout.css";
    import flatpickr from "flatpickr";
    import type {
        Options as FlatpickrOptions,
        Hook,
    } from "flatpickr/dist/types/options";

    interface Props {
        initialTimeSlotState: Record<string, boolean | string>;
        date: string | null;
        availableDates: string[];
        nextDate: string;
        canDelete: boolean;
        csrf: string;
    }

    let {
        initialTimeSlotState,
        date,
        availableDates,
        nextDate,
        canDelete,
        csrf,
    }: Props = $props();

    let dateExists = $derived(date && availableDates.indexOf(date) != -1);

    // svelte-ignore state_referenced_locally
    let timeSlotStates: Record<string, boolean | string> =
        $state(initialTimeSlotState);

    let modified = $derived(
        dateExists && !equal(initialTimeSlotState, timeSlotStates),
    );

    window.addEventListener("beforeunload", (e) => {
        if (modified) {
            e.preventDefault();
        }
    });

    function datepicker(node: Node, options: FlatpickrOptions = {}) {
        const onChange: Hook = (selectedDates: Date[], dateStr: string) => {
            node.nodeValue = dateStr;
        };
        console.log(node);
        const fp = flatpickr(node, {
            onChange: Array.isArray(options.onChange)
                ? [onChange, ...options.onChange]
                : options.onChange
                  ? [onChange, options.onChange]
                  : onChange,
            ...options,
        });

        return {
            destroy() {
                fp.destroy();
            },
        };
    }

    function loadSelectedDate(date: string) {
        let url = new URL(window.location.href);
        url.search = "?date=" + date;
        window.location.href = url.href;
    }
</script>

<div class="flex gap-3 flex-wrap my-2">
    <label for="dateViewPicker" class="min-w-fit self-end">Ver fecha:</label>
    <input
        id="dateViewPicker"
        class="form-control flex-1"
        value={date}
        use:datepicker={{
            enable: availableDates,
            onChange: (_, dateStr, __) => {
                loadSelectedDate(dateStr);
            },
        }}
    />
</div>

<form method="POST">
    <input type="hidden" name="csrf_token" value="{csrf}"/>
    <div
        class="modal fade"
        id="deleteOldDatesModal"
        tabindex="-1"
        aria-hidden="true"
    >
        <div class="modal-dialog">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title">
                        ¿Estas seguro que quieres borrar las fechas que ya
                        pasaron?
                    </h5>
                    <button
                        type="button"
                        class="close"
                        data-dismiss="modal"
                        aria-label="Close"
                    >
                        <span aria-hidden="true">&times;</span>
                    </button>
                </div>
                <div class="modal-footer">
                    <button
                        type="button"
                        class="btn btn-secondary"
                        data-dismiss="modal">Cancelar</button
                    >
                    <button
                        name="deleteOldDates"
                        type="submit"
                        class="btn btn-danger">Borrar</button
                    >
                </div>
            </div>
        </div>
    </div>
</form>

<div class="flex gap-3 flex-wrap my-2">
    <button
        class="btn btn-danger"
        data-toggle="modal"
        data-target="#deleteOldDatesModal">Borrar fechas pasadas</button
    >
    <button
        class="btn btn-primary"
        onclick={() => {
            loadSelectedDate(nextDate);
        }}>Ver siguiente fecha</button
    >
</div>

<hr />

{#if date}
    <form id="form" method="POST">
        <input type="hidden" name="csrf_token" value="{csrf}"/>
        <div
            class="modal fade"
            id="deleteModal"
            tabindex="-1"
            aria-hidden="true"
        >
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">
                            ¿Estas seguro que quieres borrar la fecha {date}?
                        </h5>
                        <button
                            type="button"
                            class="close"
                            data-dismiss="modal"
                            aria-label="Close"
                        >
                            <span aria-hidden="true">&times;</span>
                        </button>
                    </div>
                    <div class="modal-footer">
                        <button
                            type="button"
                            class="btn btn-secondary"
                            data-dismiss="modal">Cancelar</button
                        >
                        <button
                            name="delete"
                            type="submit"
                            class="btn btn-danger">Borrar {date}</button
                        >
                    </div>
                </div>
            </div>
        </div>

        <h5>
            {#if dateExists}
                Modificar fecha:
            {:else}
                Agregar fecha:
            {/if}
            {date}
            {#if modified}
                <span
                    >* (modificado, <button
                        class="btn btn-secondary"
                        type="reset"
                        onclick={() => (timeSlotStates = initialTimeSlotState)}
                        >deshacer cambios</button
                    >)</span
                >
            {/if}
        </h5>

        <div
            class="grid grid-cols-4 gap-x-2 gap-y-5 w-fit mx-auto align-middle mt-10"
        >
            {#each Object.entries(timeSlotStates) as [timeSlot, value] (timeSlot)}
                <div class="text-center w-min justify-self-end self-center">
                    {timeSlot}
                </div>
                <div class="flex w-fit gap-2">
                    <select
                        class="form-control min-w-fit flex-0"
                        name={typeof value === "boolean" ? timeSlot : null}
                        bind:value={
                            () => {
                                let v = timeSlotStates[timeSlot];
                                if (typeof v === "string") {
                                    return "other";
                                }
                                return v ? "LIBRE" : "RESERVADO";
                            },
                            (v) => {
                                if (v === "other") {
                                    timeSlotStates[timeSlot] = "NODISP";
                                } else if (v === "LIBRE") {
                                    timeSlotStates[timeSlot] = true;
                                } else if (v === "RESERVADO") {
                                    timeSlotStates[timeSlot] = false;
                                }
                            }
                        }
                    >
                        <option value="LIBRE">Libre</option>
                        <option value="RESERVADO">Reservado</option>
                        <option value="other">Otro: </option>
                    </select>
                    {#if typeof value === "string"}
                        <input
                            class="form-control text-center max-w-30"
                            name={typeof value === "string" ? timeSlot : null}
                            type="text"
                            bind:value={timeSlotStates[timeSlot]}
                        />
                    {/if}
                </div>
            {/each}
        </div>

        <div class="flex justify-end gap-4 mt-3 mb-5">
            {#if dateExists}
                <button
                    type="submit"
                    name="modify"
                    class="btn btn-warning right-0">Modificar</button
                >
                {#if canDelete}
                    <button
                        type="button"
                        class="btn btn-danger right-0"
                        data-toggle="modal"
                        data-target="#deleteModal">Borrar</button
                    >
                {/if}
            {:else}
                <button type="submit" name="add" class="btn btn-success right-0"
                    >Agregar</button
                >
            {/if}
        </div>
    </form>
{/if}
