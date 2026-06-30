<!--
  EONA-X branded header. Overrides prez-ui's base LayoutHeader (Nuxt layers:
  a component of the same name in the project wins over the base layer).
  Text wordmark only — no binary logo asset to ship in the build context.
-->
<template>
    <header class="bg-tertiary text-tertiary-foreground h-32">
        <div class="container mx-auto px-4 h-full flex justify-between items-center">
            <NuxtLink to="/" class="hidden md:block">
                <div class="flex flex-col leading-none">
                    <span class="text-[0.72rem] uppercase tracking-[0.18em] text-accent font-semibold">
                        EONA-X
                    </span>
                    <span class="text-4xl font-bold text-tertiary-foreground">
                        Eona Vocabulary Services
                    </span>
                </div>
            </NuxtLink>
        </div>
    </header>
</template>
